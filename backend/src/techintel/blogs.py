"""Engineering blog feeds, article excerpts, and mentioned repositories/papers."""

import json
import logging
from datetime import UTC, datetime
from html.parser import HTMLParser
from typing import Any

import feedparser
import httpx
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from techintel import arxiv, db, github
from techintel.keys import GitHubRepoRef, arxiv_key, key_for_url, normalize_url, url_key
from techintel.models import Checkpoint, Document, DocumentRelation, SourceRecord
from techintel.store import DocumentIn, RecordIn, save_checkpoint, upsert

logger = logging.getLogger(__name__)

FEEDS: tuple[tuple[str, str], ...] = (
    ("OpenAI", "https://openai.com/news/rss.xml"),
    ("Google Research", "https://research.google/blog/rss/"),
    ("Google DeepMind", "https://deepmind.google/blog/rss.xml"),
    ("Microsoft Research", "https://www.microsoft.com/en-us/research/feed/"),
    ("Apple Machine Learning Research", "https://machinelearning.apple.com/rss.xml"),
    ("Amazon Science", "https://www.amazon.science/index.rss"),
    ("NVIDIA Technical Blog", "https://developer.nvidia.com/blog/feed"),
    ("Hugging Face", "https://huggingface.co/blog/feed.xml"),
    ("BAIR", "https://bair.berkeley.edu/blog/feed.xml"),
    ("AWS Machine Learning", "https://aws.amazon.com/blogs/machine-learning/feed/"),
    ("Mozilla.ai", "https://blog.mozilla.ai/rss/"),
    ("Together AI", "https://www.together.ai/blog/rss.xml"),
    ("Weights & Biases", "https://wandb.ai/fully-connected/rss.xml"),
    ("Ollama", "https://ollama.com/blog/rss.xml"),
    ("Engineering at Meta", "https://engineering.fb.com/feed/"),
    ("Netflix TechBlog", "https://netflixtechblog.com/feed"),
    ("Cloudflare", "https://blog.cloudflare.com/rss/"),
    ("GitHub Engineering", "https://github.blog/engineering/feed/"),
    ("Stripe", "https://stripe.com/blog/feed.rss"),
    ("Dropbox Tech", "https://dropbox.tech/feed"),
    ("Slack Engineering", "https://slack.engineering/feed/"),
    ("Spotify Engineering", "https://engineering.atspotify.com/feed/"),
    ("Shopify Engineering", "https://shopify.engineering/blog.atom"),
    ("Canva Engineering", "https://www.canva.dev/blog/engineering/feed.xml"),
    ("Datadog Engineering", "https://www.datadoghq.com/blog/engineering/index.xml"),
    ("Salesforce Engineering", "https://engineering.salesforce.com/feed/"),
    ("Zalando Engineering", "https://engineering.zalando.com/atom.xml"),
    ("Lyft Engineering", "https://eng.lyft.com/feed"),
    ("Instacart Tech", "https://tech.instacart.com/feed"),
    ("Grab Engineering", "https://engineering.grab.com/feed.xml"),
    ("Etsy Code as Craft", "https://www.etsy.com/codeascraft/rss"),
    ("Jane Street", "https://blog.janestreet.com/feed.xml"),
    ("Databricks", "https://www.databricks.com/feed"),
    ("Vercel", "https://vercel.com/atom"),
    ("Fly.io", "https://fly.io/blog/feed.xml"),
    ("Tailscale", "https://tailscale.com/blog/index.xml"),
    ("Grafana Labs", "https://grafana.com/blog/index.xml"),
    ("HashiCorp", "https://www.hashicorp.com/blog/feed.xml"),
    ("Docker", "https://www.docker.com/blog/feed/"),
    ("Kubernetes", "https://kubernetes.io/feed.xml"),
    ("Sentry", "https://blog.sentry.io/feed.xml"),
    ("PlanetScale", "https://planetscale.com/blog/feed.atom"),
    ("Rust", "https://blog.rust-lang.org/feed.xml"),
    ("Go", "https://go.dev/blog/feed.atom"),
    ("Python Insider", "https://blog.python.org/feeds/posts/default"),
    ("Mozilla Hacks", "https://hacks.mozilla.org/feed/"),
    ("WebKit", "https://webkit.org/feed/"),
    ("Simon Willison", "https://simonwillison.net/atom/everything/"),
    ("Martin Fowler", "https://martinfowler.com/feed.atom"),
    ("The Pragmatic Engineer", "https://blog.pragmaticengineer.com/rss/"),
    ("Lilian Weng", "https://lilianweng.github.io/index.xml"),
    ("Sebastian Raschka", "https://magazine.sebastianraschka.com/feed"),
)


def make_client() -> httpx.Client:
    return httpx.Client(
        timeout=30, follow_redirects=True, headers={"User-Agent": "techintel/0.1"}
    )


class _HTML(HTMLParser):
    def __init__(self, html: str) -> None:
        super().__init__(convert_charrefs=True)
        self.text: list[str] = []
        self.hrefs: list[str] = []
        self.feed(html)
        self.close()

    def handle_data(self, data: str) -> None:
        self.text.append(data)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "a":
            for name, value in attrs:
                if name == "href" and value is not None:
                    self.hrefs.append(value)


def _html_parts(entry: Any) -> list[str]:
    return [entry.get("summary", "")] + [
        content.get("value", "") for content in entry.get("content", [])
    ]


def _description(entry: Any) -> str | None:
    parts = _html_parts(entry)
    html = parts[0] or (parts[1] if len(parts) > 1 else "")
    text = " ".join(" ".join(_HTML(html).text).split())
    return (text[:499].rstrip() + "…" if len(text) > 500 else text) or None


def _links(entry: Any) -> list[GitHubRepoRef | str]:
    found: dict[GitHubRepoRef | str, None] = {}
    for html in _html_parts(entry):
        for href in _HTML(html).hrefs:
            href = href.strip()
            if not href.startswith(("http://", "https://")):
                continue
            try:
                key = key_for_url(href)
            except ValueError:
                continue
            if isinstance(key, GitHubRepoRef) or key.startswith("arxiv:"):
                found.setdefault(key, None)
    return list(found)


def _published(entry: Any) -> datetime | None:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    return datetime(*parsed[:6], tzinfo=UTC) if parsed else None


def _resolve_repos(
    session: Session,
    client: httpx.Client,
    refs: list[GitHubRepoRef | str],
    link: str,
    seen_at: datetime,
) -> list[str] | None:
    keys: list[str] = []
    for ref in refs:
        if not isinstance(ref, GitHubRepoRef):
            continue
        session.commit()
        try:
            key = github.resolve_repo(session, client, ref, seen_at)
        except httpx.HTTPError as exc:
            session.rollback()
            logger.warning(
                "Could not attach article %s to repo %s/%s: %s",
                link,
                ref.owner,
                ref.name,
                exc,
            )
            return None
        session.commit()
        if key is not None:
            keys.append(key)
    return keys


def _relate(session: Session, article_id: int, target_id: int, record_id: int) -> None:
    session.execute(
        insert(DocumentRelation)
        .values(
            from_document_id=article_id,
            to_document_id=target_id,
            relation_type="mentions",
            confidence=1.0,
            found_in_record_id=record_id,
        )
        .on_conflict_do_nothing()
    )


def _write_entries(
    session: Session,
    github_client: httpx.Client,
    entries: Any,
    blog: str,
    feed: str,
    seen_at: datetime,
    papers: dict[int, tuple[int, list[str]]],
) -> tuple[int, bool]:
    count = 0
    complete = True
    seen: set[str] = set()
    for entry in entries:
        raw_link, raw_title = entry.get("link"), entry.get("title")
        link = raw_link.strip() if isinstance(raw_link, str) else ""
        title = " ".join(raw_title.split()) if isinstance(raw_title, str) else ""
        if not link.startswith(("http://", "https://")) or not title:
            logger.warning("Skipping invalid blog entry in %s: %s", feed, link)
            continue
        try:
            external_id = normalize_url(link)
        except ValueError:
            logger.warning("Skipping invalid blog entry in %s: %s", feed, link)
            continue
        if external_id in seen:
            continue
        seen.add(external_id)
        if (
            session.scalar(
                select(SourceRecord.id).where(
                    SourceRecord.source == "blog",
                    SourceRecord.external_id == external_id,
                )
            )
            is not None
        ):
            continue
        refs = _links(entry)
        repo_keys = _resolve_repos(session, github_client, refs, link, seen_at)
        if repo_keys is None:
            complete = False
            continue
        record_id = upsert(
            session,
            DocumentIn(
                canonical_key=url_key(link),
                type="article",
                title=title,
                canonical_url=link,
                description=_description(entry),
                published_at=_published(entry),
            ),
            RecordIn(
                source="blog",
                external_id=external_id,
                source_url=link,
                metadata={
                    "blog": blog,
                    "feed": feed,
                    "link": link,
                    "title": title,
                    **{
                        name: entry.get(name)
                        for name in ("id", "author", "published", "updated")
                    },
                },
                metrics={},
            ),
            seen_at,
        )
        article_id = session.scalars(
            select(SourceRecord.document_id).where(SourceRecord.id == record_id)
        ).one()
        for repo_key in repo_keys:
            repo_id = session.scalars(
                select(Document.id).where(Document.canonical_key == repo_key)
            ).one()
            _relate(session, article_id, repo_id, record_id)
        session.commit()
        papers[record_id] = (
            article_id,
            [ref.removeprefix("arxiv:") for ref in refs if isinstance(ref, str)],
        )
        count += 1
    return count, complete


def _write_papers(
    session: Session,
    arxiv_client: httpx.Client,
    github_client: httpx.Client,
    papers: dict[int, tuple[int, list[str]]],
    seen_at: datetime,
) -> None:
    ids = list(dict.fromkeys(pid for _, pids in papers.values() for pid in pids))
    known = set(
        session.scalars(
            select(SourceRecord.external_id).where(
                SourceRecord.source == "arxiv", SourceRecord.external_id.in_(ids)
            )
        )
    )
    missing = [pid for pid in ids if pid not in known]
    if missing:
        arxiv.write_papers(
            session,
            arxiv_client,
            github_client,
            missing,
            {},
            {},
            seen_at,
            sleep_first=False,
        )
    documents = {
        key: document_id
        for key, document_id in session.execute(
            select(Document.canonical_key, Document.id).where(
                Document.canonical_key.in_([arxiv_key(pid) for pid in ids])
            )
        )
    }
    for record_id, (article_id, pids) in papers.items():
        for pid in pids:
            if (paper_id := documents.get(arxiv_key(pid))) is not None:
                _relate(session, article_id, paper_id, record_id)
    session.commit()


def collect(
    client: httpx.Client,
    arxiv_client: httpx.Client,
    github_client: httpx.Client,
    seen_at: datetime,
    feeds: tuple[tuple[str, str], ...] = FEEDS,
) -> int:
    count = 0
    failed = 0
    papers: dict[int, tuple[int, list[str]]] = {}
    with db.SessionLocal() as session:
        for blog, feed in feeds:
            checkpoint = session.get(Checkpoint, ("blog", feed))
            cursor = checkpoint.cursor if checkpoint else None
            validators = json.loads(cursor) if cursor else {}
            headers = {
                header: validators[key]
                for key, header in (
                    ("etag", "If-None-Match"),
                    ("last_modified", "If-Modified-Since"),
                )
                if validators.get(key) is not None
            }
            try:
                response = client.get(feed, headers=headers)
                if response.status_code != 304:
                    response.raise_for_status()
            except httpx.HTTPError as exc:
                logger.warning("Could not read blog feed %s: %s", feed, exc)
                failed += 1
                continue
            if response.status_code == 304:
                save_checkpoint(session, "blog", feed, cursor, seen_at)
                session.commit()
                continue
            parsed = feedparser.parse(response.content)
            if parsed.bozo and not parsed.entries:
                logger.warning(
                    "Could not parse blog feed %s: %s", feed, parsed.bozo_exception
                )
                failed += 1
                continue
            written, complete = _write_entries(
                session, github_client, parsed.entries, blog, feed, seen_at, papers
            )
            count += written
            if complete:
                cursor = json.dumps(
                    {
                        "etag": response.headers.get("ETag"),
                        "last_modified": response.headers.get("Last-Modified"),
                    }
                )
                save_checkpoint(session, "blog", feed, cursor, seen_at)
                session.commit()
            else:
                logger.warning(
                    "Keeping blog checkpoint for %s: unresolved repositories", feed
                )
        _write_papers(session, arxiv_client, github_client, papers, seen_at)
    if feeds and failed == len(feeds):
        raise RuntimeError("Every blog feed failed")
    return count
