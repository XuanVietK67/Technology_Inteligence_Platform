"""Scheduled GitHub, Hacker News, HF, arXiv, and engineering blog collection."""

from datetime import UTC, date, datetime, timedelta
from typing import cast

import httpx
from prefect import flow, serve, task
from prefect.cache_policies import NO_CACHE
from prefect.deployments.runner import RunnerDeployment
from prefect.tasks import exponential_backoff

from techintel import arxiv, blogs, github, hackernews, hf_hub, huggingface, trending


@task(
    retries=3,
    retry_delay_seconds=exponential_backoff(backoff_factor=10),
    cache_policy=NO_CACHE,
)
def save_search_page(
    client: httpx.Client,
    start: datetime,
    end: datetime,
    page: int,
    seen_at: datetime,
    min_stars: int = 50,
) -> int:
    return github.save_search_page(client, start, end, page, seen_at, min_stars)


@task(
    retries=3,
    retry_delay_seconds=exponential_backoff(backoff_factor=10),
    cache_policy=NO_CACHE,
)
def refresh_batch(client: httpx.Client, node_ids: list[str], seen_at: datetime) -> None:
    github.refresh_batch(client, node_ids, seen_at)


@flow(name="github-discovery")
def github_discovery(days: int = 30, min_stars: int = 50) -> None:
    seen_at = datetime.now(UTC)
    with github.make_client() as client:
        github.discover(
            client,
            seen_at - timedelta(days=days),
            seen_at,
            seen_at,
            min_stars,
            save_page=save_search_page,
        )
    trending.refresh()


@flow(name="github-refresh")
def github_refresh(stop_threshold: int = 10) -> int:
    seen_at = datetime.now(UTC)
    with github.make_client() as client:
        result = github.refresh(
            client, seen_at, stop_threshold, refresh_batch=refresh_batch
        )
    trending.refresh()
    return result


@flow(name="hackernews-collect")
def hackernews_collect() -> int:
    seen_at = datetime.now(UTC)
    with hackernews.make_client() as hn_client, github.make_client() as github_client:
        result = hackernews.collect(hn_client, github_client, seen_at)
    trending.refresh()
    return result


@flow(name="hf-papers-collect")
def hf_papers_collect() -> int:
    seen_at = datetime.now(UTC)
    with (
        huggingface.make_client() as hf_client,
        arxiv.make_client() as arxiv_client,
        github.make_client() as github_client,
    ):
        result = huggingface.collect(hf_client, arxiv_client, github_client, seen_at)
    trending.refresh()
    return result


@flow(name="hf-hub-collect")
def hf_hub_collect() -> int:
    seen_at = datetime.now(UTC)
    with (
        huggingface.make_client() as hf_client,
        arxiv.make_client() as arxiv_client,
        github.make_client() as github_client,
    ):
        result = hf_hub.collect(hf_client, arxiv_client, github_client, seen_at)
    trending.refresh()
    return result


@flow(name="blogs-collect")
def blogs_collect() -> int:
    seen_at = datetime.now(UTC)
    with (
        blogs.make_client() as blog_client,
        arxiv.make_client() as arxiv_client,
        github.make_client() as github_client,
    ):
        result = blogs.collect(blog_client, arxiv_client, github_client, seen_at)
    trending.refresh()
    return result


@flow(name="arxiv-category-collect")
def arxiv_category_collect() -> int:
    seen_at = datetime.now(UTC)
    with (
        arxiv.make_rss_client() as rss_client,
        arxiv.make_client() as arxiv_client,
        github.make_client() as github_client,
    ):
        result = arxiv.collect(rss_client, arxiv_client, github_client, seen_at)
    trending.refresh()
    return result


@flow(name="arxiv-backfill")
def arxiv_backfill(
    from_date: date, until_date: date, categories: list[str] | None = None
) -> int:
    seen_at = datetime.now(UTC)
    with (
        arxiv.make_oai_client() as oai_client,
        arxiv.make_client() as arxiv_client,
        github.make_client() as github_client,
    ):
        result = arxiv.backfill(
            oai_client,
            arxiv_client,
            github_client,
            from_date,
            until_date,
            arxiv.CATEGORIES if categories is None else categories,
            seen_at,
        )
    trending.refresh()
    return result


if __name__ == "__main__":
    # The synchronous entry point returns deployments rather than coroutines.
    serve(
        cast(
            RunnerDeployment,
            github_discovery.to_deployment("github-discovery", cron="0 */6 * * *"),
        ),
        cast(
            RunnerDeployment,
            github_refresh.to_deployment("github-refresh", cron="0 3-21/6 * * *"),
        ),
        cast(
            RunnerDeployment,
            hackernews_collect.to_deployment("hackernews-collect", cron="*/15 * * * *"),
        ),
        cast(
            RunnerDeployment,
            hf_papers_collect.to_deployment("hf-papers-collect", cron="30 */4 * * *"),
        ),
        cast(
            RunnerDeployment,
            hf_hub_collect.to_deployment("hf-hub-collect", cron="0 2 * * *"),
        ),
        cast(
            RunnerDeployment,
            arxiv_category_collect.to_deployment(
                "arxiv-category-collect", cron="10 6 * * 1-5"
            ),
        ),
        cast(RunnerDeployment, arxiv_backfill.to_deployment("arxiv-backfill")),
        cast(
            RunnerDeployment,
            blogs_collect.to_deployment("blogs-collect", cron="20 * * * *"),
        ),
    )
