"""Engineering blogs collector: feed list, conditional GET, parsing, links (#23)."""

import json
import logging
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any
from xml.sax.saxutils import escape

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, insert, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from test_arxiv import warnings
from test_huggingface import (
    ARXIV_BASE,
    arxiv_handler,
    count,
    document,
    github_handler,
    ids,
    record,
    records,
    relations,
    repo_payload,
    seed,
    seed_repo,
)

from techintel import arxiv, blogs, db, flows, github, trending
from techintel.api.main import app
from techintel.keys import url_key
from techintel.models import Checkpoint, Document, DocumentRelation, SourceRecord
from techintel.store import DocumentIn, RecordIn, upsert

NOW = datetime(2026, 6, 10, 12, 20, tzinfo=UTC)
LATER = NOW + timedelta(hours=1)
A = "https://alpha.example/feed.xml"
B = "https://beta.example/atom.xml"
C = "https://gamma.example/rss"
D = "https://delta.example/feed"
E = "https://epsilon.example/feed"
ALPHA = (("Alpha", A),)
ALPHA_BETA = (("Alpha", A), ("Beta", B))
ETAG = '"v1-abc"'
LAST_MODIFIED = "Mon, 08 Jun 2026 10:00:00 GMT"
HTML_PAGE = (
    '<!DOCTYPE html><html><head><meta charset="utf-8"><title>Blog</title></head>'
    "<body><p>Not a feed<br></body></html>"
)
META_KEYS = {"blog", "feed", "id", "link", "title", "author", "published", "updated"}

EXPECTED_FEEDS = """
OpenAI|https://openai.com/news/rss.xml
Google Research|https://research.google/blog/rss/
Google DeepMind|https://deepmind.google/blog/rss.xml
Microsoft Research|https://www.microsoft.com/en-us/research/feed/
Apple Machine Learning Research|https://machinelearning.apple.com/rss.xml
Amazon Science|https://www.amazon.science/index.rss
NVIDIA Technical Blog|https://developer.nvidia.com/blog/feed
Hugging Face|https://huggingface.co/blog/feed.xml
BAIR|https://bair.berkeley.edu/blog/feed.xml
AWS Machine Learning|https://aws.amazon.com/blogs/machine-learning/feed/
Mozilla.ai|https://blog.mozilla.ai/rss/
Together AI|https://www.together.ai/blog/rss.xml
Weights & Biases|https://wandb.ai/fully-connected/rss.xml
Ollama|https://ollama.com/blog/rss.xml
Engineering at Meta|https://engineering.fb.com/feed/
Netflix TechBlog|https://netflixtechblog.com/feed
Cloudflare|https://blog.cloudflare.com/rss/
GitHub Engineering|https://github.blog/engineering/feed/
Stripe|https://stripe.com/blog/feed.rss
Dropbox Tech|https://dropbox.tech/feed
Slack Engineering|https://slack.engineering/feed/
Spotify Engineering|https://engineering.atspotify.com/feed/
Shopify Engineering|https://shopify.engineering/blog.atom
Canva Engineering|https://www.canva.dev/blog/engineering/feed.xml
Datadog Engineering|https://www.datadoghq.com/blog/engineering/index.xml
Salesforce Engineering|https://engineering.salesforce.com/feed/
Zalando Engineering|https://engineering.zalando.com/atom.xml
Lyft Engineering|https://eng.lyft.com/feed
Instacart Tech|https://tech.instacart.com/feed
Grab Engineering|https://engineering.grab.com/feed.xml
Etsy Code as Craft|https://www.etsy.com/codeascraft/rss
Jane Street|https://blog.janestreet.com/feed.xml
Databricks|https://www.databricks.com/feed
Vercel|https://vercel.com/atom
Fly.io|https://fly.io/blog/feed.xml
Tailscale|https://tailscale.com/blog/index.xml
Grafana Labs|https://grafana.com/blog/index.xml
HashiCorp|https://www.hashicorp.com/blog/feed.xml
Docker|https://www.docker.com/blog/feed/
Kubernetes|https://kubernetes.io/feed.xml
Sentry|https://blog.sentry.io/feed.xml
PlanetScale|https://planetscale.com/blog/feed.atom
Rust|https://blog.rust-lang.org/feed.xml
Go|https://go.dev/blog/feed.atom
Python Insider|https://blog.python.org/feeds/posts/default
Mozilla Hacks|https://hacks.mozilla.org/feed/
WebKit|https://webkit.org/feed/
Simon Willison|https://simonwillison.net/atom/everything/
Martin Fowler|https://martinfowler.com/feed.atom
The Pragmatic Engineer|https://blog.pragmaticengineer.com/rss/
Lilian Weng|https://lilianweng.github.io/index.xml
Sebastian Raschka|https://magazine.sebastianraschka.com/feed
"""

Reply = Callable[[httpx.Request], httpx.Response]


# ---------------------------------------------------------------- helpers


def item(
    link: str | None,
    title: str,
    *,
    description: str | None = None,
    content: str | None = None,
    guid: str | None = None,
    author: str | None = None,
    pub_date: str | None = None,
) -> str:
    """One RSS 2.0 <item>; description and content are HTML, escaped here."""
    parts = [f"<title>{escape(title)}</title>"]
    if link is not None:
        parts.append(f"<link>{escape(link)}</link>")
    if guid is not None:
        parts.append(f'<guid isPermaLink="false">{escape(guid)}</guid>')
    if author is not None:
        parts.append(f"<dc:creator>{escape(author)}</dc:creator>")
    if pub_date is not None:
        parts.append(f"<pubDate>{pub_date}</pubDate>")
    if description is not None:
        parts.append(f"<description>{escape(description)}</description>")
    if content is not None:
        parts.append(f"<content:encoded>{escape(content)}</content:encoded>")
    return "<item>" + "".join(parts) + "</item>"


def rss(*items: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<rss version="2.0" xmlns:dc="http://purl.org/dc/elements/1.1/"'
        ' xmlns:content="http://purl.org/rss/1.0/modules/content/">'
        "<channel><title>Blog</title><link>https://blog.example/</link>"
        "<description>Posts</description>" + "".join(items) + "</channel></rss>"
    )


def atom_entry(
    link: str,
    title: str,
    *,
    entry_id: str | None = None,
    summary: str | None = None,
    content: str | None = None,
    author: str | None = None,
    published: str | None = None,
    updated: str | None = None,
) -> str:
    """One Atom 1.0 <entry>; summary and content are HTML, escaped here."""
    parts = [
        f"<title>{escape(title)}</title>",
        f'<link rel="alternate" href="{escape(link)}"/>',
    ]
    if entry_id is not None:
        parts.append(f"<id>{escape(entry_id)}</id>")
    if author is not None:
        parts.append(f"<author><name>{escape(author)}</name></author>")
    if published is not None:
        parts.append(f"<published>{published}</published>")
    if updated is not None:
        parts.append(f"<updated>{updated}</updated>")
    if summary is not None:
        parts.append(f'<summary type="html">{escape(summary)}</summary>')
    if content is not None:
        parts.append(f'<content type="html">{escape(content)}</content>')
    return "<entry>" + "".join(parts) + "</entry>"


def atom(*entries: str) -> str:
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<feed xmlns="http://www.w3.org/2005/Atom"><title>Blog</title>'
        "<id>urn:blog</id><updated>2026-06-09T00:00:00Z</updated>"
        + "".join(entries)
        + "</feed>"
    )


def ok(
    body: str,
    *,
    etag: str | None = None,
    last_modified: str | None = None,
    content_type: str = "application/xml",
) -> Reply:
    """200 with the given validators; 304 when the request sends one back."""
    headers = {"Content-Type": content_type}
    if etag is not None:
        headers["ETag"] = etag
    if last_modified is not None:
        headers["Last-Modified"] = last_modified

    def reply(request: httpx.Request) -> httpx.Response:
        if (etag is not None and request.headers.get("If-None-Match") == etag) or (
            last_modified is not None
            and request.headers.get("If-Modified-Since") == last_modified
        ):
            return httpx.Response(304)
        return httpx.Response(200, text=body, headers=headers)

    return reply


def fail(status: int) -> Reply:
    return lambda request: httpx.Response(status, text="error page")


def refuse(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("Connection refused", request=request)


@dataclass
class Web:
    """Every feed URL the test serves; requests are kept in order."""

    feeds: dict[str, Reply]
    requests: list[httpx.Request] = field(default_factory=lambda: [])

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        url = str(request.url)
        if url not in self.feeds:
            raise AssertionError(f"unexpected feed request {url}")
        return self.feeds[url](request)


@dataclass
class Calls:
    arxiv: list[httpx.Request] = field(default_factory=lambda: [])
    github: list[str] = field(default_factory=lambda: [])


def run(
    web: Web,
    feeds: tuple[tuple[str, str], ...],
    *,
    seen_at: datetime = NOW,
    repos: dict[str, tuple[int, dict[str, Any]]] | None = None,
    entries: dict[str, str] | None = None,
    calls: Calls | None = None,
) -> int:
    """entries=None answers every arXiv ID; repos maps GitHub paths to replies."""
    calls = calls if calls is not None else Calls()
    return blogs.collect(
        httpx.Client(transport=httpx.MockTransport(web), follow_redirects=True),
        httpx.Client(
            base_url=ARXIV_BASE,
            transport=httpx.MockTransport(arxiv_handler(entries, [], [], calls.arxiv)),
            follow_redirects=True,
        ),
        httpx.Client(
            base_url="https://api.github.com",
            transport=httpx.MockTransport(github_handler(repos or {}, calls.github)),
            follow_redirects=True,
        ),
        seen_at,
        feeds=feeds,
    )


def checkpoint(session: Session, url: str) -> Any:
    return session.execute(
        select(Checkpoint.cursor, Checkpoint.last_success_at).where(
            Checkpoint.source == "blog", Checkpoint.scope == url
        )
    ).one_or_none()


def cursor(session: Session, url: str) -> dict[str, Any]:
    row = checkpoint(session, url)
    assert row is not None, url
    return json.loads(row.cursor)


def repo_key(repo_id: int, full_name: str) -> str:
    return github.to_upsert(repo_payload(repo_id, full_name))[0].canonical_key


def blog_record_id(session: Session, link: str) -> int:
    row = record(session, "blog", link)
    assert row is not None, link
    return row.id


@pytest.fixture
def session() -> Iterator[Session]:
    with db.SessionLocal() as s:
        yield s


@pytest.fixture(autouse=True)
def sleeps(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    calls: list[float] = []
    monkeypatch.setattr(time, "sleep", calls.append)
    return calls


# ---------------------------------------------------------------- B1 feed list


def test_b1_feeds_are_the_52_chosen_blogs_in_order() -> None:
    expected = tuple(
        tuple(line.split("|")) for line in EXPECTED_FEEDS.strip().splitlines()
    )
    assert blogs.FEEDS == expected
    assert len(blogs.FEEDS) == 52
    assert all(url.startswith("https://") for _, url in blogs.FEEDS)
    assert len({url for _, url in blogs.FEEDS}) == 52
    assert len({name for name, _ in blogs.FEEDS}) == 52


def test_b1_make_client_sends_user_agent_and_follows_redirects() -> None:
    with blogs.make_client() as client:
        assert client.headers["User-Agent"] == "techintel/0.1"
        assert client.follow_redirects is True
        assert client.timeout == httpx.Timeout(30)


def test_b1_one_get_per_feed_in_order_without_sleeping(
    session: Session, sleeps: list[float]
) -> None:
    web = Web({C: ok(rss()), A: ok(rss()), B: ok(atom())})

    assert run(web, (("Gamma", C), ("Alpha", A), ("Beta", B))) == 0

    assert [(r.method, str(r.url)) for r in web.requests] == [
        ("GET", C),
        ("GET", A),
        ("GET", B),
    ]
    assert sleeps == []


# ---------------------------------------------------------------- B2 conditional GET


def test_b2_second_run_sends_validators_and_a_304_writes_nothing(
    session: Session,
) -> None:
    link = "https://alpha.example/p/1"
    web = Web(
        {A: ok(rss(item(link, "Post one")), etag=ETAG, last_modified=LAST_MODIFIED)}
    )

    assert run(web, ALPHA) == 1

    first = web.requests[0]
    assert "If-None-Match" not in first.headers
    assert "If-Modified-Since" not in first.headers
    assert cursor(session, A) == {"etag": ETAG, "last_modified": LAST_MODIFIED}
    assert checkpoint(session, A).last_success_at == NOW
    totals = (count(session, Document), count(session, SourceRecord))

    assert run(web, ALPHA, seen_at=LATER) == 0

    second = web.requests[1]
    assert second.headers["If-None-Match"] == ETAG
    assert second.headers["If-Modified-Since"] == LAST_MODIFIED
    assert cursor(session, A) == {"etag": ETAG, "last_modified": LAST_MODIFIED}
    assert checkpoint(session, A).last_success_at == LATER
    assert (count(session, Document), count(session, SourceRecord)) == totals
    assert record(session, "blog", link).last_seen_at == NOW


def test_b2_only_the_validators_the_feed_sent_are_sent_back(
    session: Session,
) -> None:
    web = Web(
        {
            A: ok(
                rss(item("https://alpha.example/p/1", "Post")),
                last_modified=LAST_MODIFIED,
            ),
            B: ok(atom()),
        }
    )

    run(web, ALPHA_BETA)

    assert cursor(session, A) == {"etag": None, "last_modified": LAST_MODIFIED}
    assert cursor(session, B) == {"etag": None, "last_modified": None}

    run(web, ALPHA_BETA, seen_at=LATER)

    alpha, beta = web.requests[2:]
    assert "If-None-Match" not in alpha.headers
    assert alpha.headers["If-Modified-Since"] == LAST_MODIFIED
    assert "If-None-Match" not in beta.headers
    assert "If-Modified-Since" not in beta.headers
    assert checkpoint(session, B).last_success_at == LATER


# ---------------------------------------------------------------- B3 failing feeds


def test_b3_failing_feeds_are_logged_and_skipped(
    session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.WARNING)
    web = Web(
        {
            A: fail(500),
            B: refuse,
            C: ok(HTML_PAGE, content_type="text/html"),
            D: ok(rss(item("https://delta.example/p/1", "Delta post"))),
            E: ok(rss()),
        }
    )
    feeds = (("Alpha", A), ("Beta", B), ("Gamma", C), ("Delta", D), ("Epsilon", E))

    assert run(web, feeds) == 1

    logged = warnings(caplog)
    for url in (A, B, C):
        assert any(url in message for message in logged), (url, logged)
        assert checkpoint(session, url) is None
    assert not any(D in message or E in message for message in logged), logged
    assert checkpoint(session, D) is not None
    assert checkpoint(session, E) is not None
    assert set(records(session, "blog")) == {"https://delta.example/p/1"}


def test_b3_404_is_a_failing_feed(
    session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.WARNING)
    web = Web({A: fail(404), B: ok(atom())})

    assert run(web, ALPHA_BETA) == 0

    assert any(A in message for message in warnings(caplog))
    assert checkpoint(session, A) is None


def test_b3_every_feed_failing_raises_and_writes_nothing(session: Session) -> None:
    web = Web({A: fail(503), B: refuse})

    with pytest.raises(RuntimeError):
        run(web, ALPHA_BETA)

    assert count(session, Document) == 0
    assert count(session, Checkpoint) == 0


def test_b3_no_feeds_is_not_an_error(session: Session) -> None:
    assert run(Web({}), ()) == 0


# ---------------------------------------------------------------- B4 valid entries


def test_b4_invalid_entries_are_skipped_with_a_warning(
    session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.WARNING)
    body = rss(
        item(None, "No link"),
        item("mailto:team@alpha.example", "Mail link"),
        item("/posts/relative", "Relative link"),
        item("https://alpha.example/p/blank", "   "),
        item("https://alpha.example/p/ok", "Valid post"),
    )

    assert run(Web({A: ok(body, etag=ETAG)}), ALPHA) == 1

    assert set(records(session, "blog")) == {"https://alpha.example/p/ok"}
    assert len(warnings(caplog)) >= 4
    assert cursor(session, A) == {"etag": ETAG, "last_modified": None}


def test_b4_malformed_link_is_skipped_and_does_not_stop_the_run(
    session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.WARNING)
    # urlsplit raises ValueError on both links; feedparser passes them through.
    body = rss(
        item("https://[bad/post", "Broken IPv6 host"),
        item("https://exa／mple.com/p", "Broken NFKC host"),
        item("https://alpha.example/p/ok", "Valid post"),
    )
    beta = rss(item("https://beta.example/p/1", "Beta post"))

    assert run(Web({A: ok(body, etag=ETAG), B: ok(beta)}), ALPHA_BETA) == 2

    assert set(records(session, "blog")) == {
        "https://alpha.example/p/ok",
        "https://beta.example/p/1",
    }
    assert any("[bad" in message for message in warnings(caplog))
    assert cursor(session, A) == {"etag": ETAG, "last_modified": None}


def test_b4_duplicate_urls_keep_the_first_entry_of_the_first_feed(
    session: Session,
) -> None:
    alpha = rss(
        item("https://alpha.example/p/1?utm_source=rss", "First copy", guid="a-1"),
        item("https://alpha.example/p/1", "Second copy", guid="a-2"),
    )
    beta = atom(
        atom_entry(
            "https://www.alpha.example/p/1/?utm_medium=feed",
            "Beta copy",
            entry_id="b-1",
        )
    )

    assert run(Web({A: ok(alpha), B: ok(beta)}), ALPHA_BETA) == 1

    rows = records(session, "blog")
    assert list(rows) == ["https://alpha.example/p/1"]
    meta = rows["https://alpha.example/p/1"].meta
    assert (meta["blog"], meta["feed"], meta["id"], meta["title"], meta["link"]) == (
        "Alpha",
        A,
        "a-1",
        "First copy",
        "https://alpha.example/p/1?utm_source=rss",
    )
    assert document(session, "url:https://alpha.example/p/1").title == "First copy"
    assert checkpoint(session, B) is not None


# ---------------------------------------------------------------- B5 only new posts


def test_b5_unchanged_feed_without_validators_writes_nothing_new(
    session: Session,
) -> None:
    link = "https://alpha.example/p/1"
    body = rss(
        item(
            link,
            "Post",
            description='<a href="https://github.com/o/r">code</a>'
            ' <a href="https://arxiv.org/abs/2401.12345">paper</a>',
        )
    )
    repos = {"/repos/o/r": (200, repo_payload(101, "o/r"))}
    first = Calls()

    assert run(Web({A: ok(body)}), ALPHA, repos=repos, calls=first) == 1
    assert first.github and first.arxiv

    def totals() -> tuple[int, ...]:
        return (
            count(session, Document),
            count(session, SourceRecord),
            count(session, DocumentRelation),
        )

    before = totals()
    second = Calls()

    assert run(Web({A: ok(body)}), ALPHA, seen_at=LATER, repos=repos, calls=second) == 0

    assert (second.github, second.arxiv) == ([], [])
    assert totals() == before
    assert record(session, "blog", link).last_seen_at == NOW
    assert checkpoint(session, A).last_success_at == LATER


# ---------------------------------------------------------------- B6 mapping (parse)


def test_b6_rss_item_maps_to_article_document_and_blog_record(
    session: Session,
) -> None:
    link = "https://alpha.example/p/1"
    body = rss(
        item(
            f"  {link}  ",
            "  Hello\n   World ",
            guid="g-1",
            author="Jane Doe",
            pub_date=LAST_MODIFIED,
            description="<p>Fish &amp; chips,\n  <b>hot</b> &lt;now&gt;</p>",
        )
    )

    assert run(Web({A: ok(body)}), ALPHA) == 1

    doc = document(session, url_key(link))
    assert (doc.type, doc.title, doc.canonical_url, doc.description, doc.topics) == (
        "article",
        "Hello World",
        link,
        "Fish & chips, hot <now>",
        [],
    )
    assert doc.published_at == datetime(2026, 6, 8, 10, 0, tzinfo=UTC)
    rec = record(session, "blog", link)
    assert (rec.source_url, rec.metrics) == (link, {})
    assert set(rec.meta) == META_KEYS
    assert {key: rec.meta[key] for key in META_KEYS - {"updated"}} == {
        "blog": "Alpha",
        "feed": A,
        "id": "g-1",
        "link": link,
        "title": "Hello World",
        "author": "Jane Doe",
        "published": LAST_MODIFIED,
    }


def test_b6_atom_entries_map_content_excerpt_and_missing_fields(
    session: Session,
) -> None:
    long_text = " ".join(f"word{n}" for n in range(200)) + " TAILMARKER"
    body = atom(
        atom_entry(
            "https://beta.example/a/1",
            "Atom post",
            entry_id="urn:a1",
            author="Bob",
            updated="2026-06-09T08:30:00Z",
            content=f"<p>{long_text}</p>",
        ),
        atom_entry("https://beta.example/a/2", "Bare post", entry_id="urn:a2"),
        atom_entry(
            "https://beta.example/a/3",
            "Empty summary",
            published="2026-06-07T08:00:00Z",
            updated="2026-06-09T08:30:00Z",
            summary="<p> <img src='https://beta.example/x.png'> </p>",
        ),
    )

    assert run(Web({B: ok(body)}), (("Beta", B),)) == 3

    first = document(session, "url:https://beta.example/a/1")
    assert first.type == "article"
    assert first.description == long_text[:499].rstrip() + "…"
    assert len(first.description) <= 500
    assert first.published_at == datetime(2026, 6, 9, 8, 30, tzinfo=UTC)
    first_rec = record(session, "blog", "https://beta.example/a/1")
    assert first_rec.meta == {
        "blog": "Beta",
        "feed": B,
        "id": "urn:a1",
        "link": "https://beta.example/a/1",
        "title": "Atom post",
        "author": "Bob",
        "published": None,
        "updated": "2026-06-09T08:30:00Z",
    }
    assert "TAILMARKER" not in json.dumps(first_rec.meta)

    bare = document(session, "url:https://beta.example/a/2")
    assert (bare.description, bare.published_at) == (None, None)
    bare_meta = record(session, "blog", "https://beta.example/a/2").meta
    assert set(bare_meta) == META_KEYS
    assert (bare_meta["author"], bare_meta["published"], bare_meta["updated"]) == (
        None,
        None,
        None,
    )

    empty = document(session, "url:https://beta.example/a/3")
    assert empty.description is None
    assert empty.published_at == datetime(2026, 6, 7, 8, 0, tzinfo=UTC)

    stored = session.scalar(
        select(func.count())
        .select_from(Document)
        .where(Document.description.contains("TAILMARKER"))
    )
    assert stored == 0


def test_b6_blog_post_takes_over_the_hn_link_document(session: Session) -> None:
    link = "https://alpha.example/p/1"
    upsert(
        session,
        DocumentIn(url_key(link), "link", "HN title", link),
        RecordIn(
            "hackernews",
            "4242",
            "https://news.ycombinator.com/item?id=4242",
            {"url": link},
            {"points": 50, "comments": 3},
        ),
        NOW - timedelta(hours=1),
    )
    session.commit()
    hn_id = document(session, url_key(link)).id

    body = rss(item(link, "Blog title", description="Blog summary"))
    assert run(Web({A: ok(body)}), ALPHA) == 1

    doc = document(session, url_key(link))
    assert (doc.id, doc.type, doc.title, doc.description) == (
        hn_id,
        "article",
        "Blog title",
        "Blog summary",
    )
    sources = session.scalars(
        select(SourceRecord.source).where(SourceRecord.document_id == hn_id)
    ).all()
    assert sorted(sources) == ["blog", "hackernews"]


# ---------------------------------------------------------------- B7-B8 links, repos


def test_b7_anchor_links_become_mentions_of_repos_and_papers(
    session: Session,
) -> None:
    post = "https://alpha.example/p/1"
    other = "https://beta.example/a/1"
    alpha = rss(
        item(
            post,
            "Links",
            description=(
                '<p>Code <a href="https://github.com/o/r/tree/main">repo</a>,'
                ' again <a href="https://github.com/O/R">same</a>.'
                ' Papers <a href="https://arxiv.org/abs/2401.12345v2">abs</a>,'
                ' <a href="https://arxiv.org/pdf/2402.00001">pdf</a>,'
                ' <a href="https://huggingface.co/papers/2403.00002">hf</a>.'
                ' Not links: <img src="https://github.com/img/pic/raw/main/a.png">,'
                " https://github.com/text/url,"
                ' <a href="https://github.com/features/copilot">features</a>,'
                ' <a href="/relative/x">relative</a>,'
                ' <a href="mailto:a@b.example">mail</a>.</p>'
            ),
        )
    )
    beta = atom(
        atom_entry(
            other,
            "Content link",
            summary="Plain summary",
            content='<p>See <a href="https://github.com/other/thing">it</a>.</p>',
        )
    )
    repos = {
        "/repos/o/r": (200, repo_payload(101, "o/r")),
        "/repos/other/thing": (200, repo_payload(202, "other/thing")),
    }
    calls = Calls()

    assert (
        run(Web({A: ok(alpha), B: ok(beta)}), ALPHA_BETA, repos=repos, calls=calls) == 2
    )

    assert calls.github == ["/repos/o/r", "/repos/other/thing"]
    assert len(calls.arxiv) == 1
    assert ids(calls.arxiv[0]) == ["2401.12345", "2402.00001", "2403.00002"]
    post_rec = blog_record_id(session, post)
    other_rec = blog_record_id(session, other)
    assert relations(session) == {
        (url_key(post), repo_key(101, "o/r"), "mentions", 1.0, post_rec),
        (url_key(post), "arxiv:2401.12345", "mentions", 1.0, post_rec),
        (url_key(post), "arxiv:2402.00001", "mentions", 1.0, post_rec),
        (url_key(post), "arxiv:2403.00002", "mentions", 1.0, post_rec),
        (url_key(other), repo_key(202, "other/thing"), "mentions", 1.0, other_rec),
    }


def test_b8_missing_repo_is_skipped_and_a_stopped_repo_is_tracked_again(
    session: Session,
) -> None:
    payload = repo_payload(101, "o/r")
    seed_repo(session, payload)
    gh_external_id = github.to_upsert(payload)[1].external_id
    session.execute(
        update(SourceRecord)
        .where(SourceRecord.source == "github")
        .values(tracking_stopped_at=NOW - timedelta(days=10))
    )
    session.commit()
    post = "https://alpha.example/p/1"
    body = rss(
        item(
            post,
            "Repos",
            description='<a href="https://github.com/o/r">kept</a>'
            ' <a href="https://github.com/gone/repo">gone</a>',
        )
    )
    repos = {
        "/repos/o/r": (200, payload),
        "/repos/gone/repo": (404, {"message": "Not Found"}),
    }

    assert run(Web({A: ok(body)}), ALPHA, repos=repos) == 1

    assert relations(session) == {
        (
            url_key(post),
            repo_key(101, "o/r"),
            "mentions",
            1.0,
            blog_record_id(session, post),
        )
    }
    tracking = session.execute(
        select(
            SourceRecord.tracking_started_at, SourceRecord.tracking_stopped_at
        ).where(
            SourceRecord.source == "github", SourceRecord.external_id == gh_external_id
        )
    ).one()
    assert tuple(tracking) == (NOW, None)
    assert checkpoint(session, A) is not None


def test_b8_github_error_skips_the_post_and_keeps_the_old_checkpoint(
    session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.WARNING)
    broken = "https://alpha.example/p/1"
    fine = "https://alpha.example/p/2"
    web = Web(
        {
            A: ok(
                rss(
                    item(
                        broken,
                        "Broken",
                        description='<a href="https://github.com/boom/repo">x</a>',
                    ),
                    item(
                        fine,
                        "Fine",
                        description='<a href="https://github.com/o/r">y</a>',
                    ),
                ),
                etag=ETAG,
            )
        }
    )
    repos: dict[str, tuple[int, dict[str, Any]]] = {
        "/repos/boom/repo": (500, {"message": "Server Error"}),
        "/repos/o/r": (200, repo_payload(101, "o/r")),
    }

    assert run(web, ALPHA, repos=repos) == 1

    assert set(records(session, "blog")) == {fine}
    assert checkpoint(session, A) is None
    assert warnings(caplog)

    repos["/repos/boom/repo"] = (200, repo_payload(303, "boom/repo"))
    assert run(web, ALPHA, seen_at=LATER, repos=repos) == 1

    assert "If-None-Match" not in web.requests[1].headers
    assert set(records(session, "blog")) == {broken, fine}
    assert (
        url_key(broken),
        repo_key(303, "boom/repo"),
        "mentions",
        1.0,
        blog_record_id(session, broken),
    ) in relations(session)
    assert cursor(session, A) == {"etag": ETAG, "last_modified": None}


# ---------------------------------------------------------------- B9 papers


def test_b9_missing_papers_are_fetched_once_in_mention_order(
    session: Session,
) -> None:
    first = "https://alpha.example/p/1"
    second = "https://alpha.example/p/2"
    body = rss(
        item(
            first,
            "First",
            description='<a href="https://arxiv.org/abs/2402.00001">a</a>'
            ' <a href="https://arxiv.org/abs/2401.12345">b</a>',
        ),
        item(
            second,
            "Second",
            description='<a href="https://arxiv.org/abs/2401.12345">b</a>'
            ' <a href="https://arxiv.org/abs/2403.00002">c</a>',
        ),
    )
    calls = Calls()

    assert run(Web({A: ok(body)}), ALPHA, calls=calls) == 2

    assert len(calls.arxiv) == 1
    assert ids(calls.arxiv[0]) == ["2402.00001", "2401.12345", "2403.00002"]
    first_rec = blog_record_id(session, first)
    second_rec = blog_record_id(session, second)
    assert relations(session) == {
        (url_key(first), "arxiv:2402.00001", "mentions", 1.0, first_rec),
        (url_key(first), "arxiv:2401.12345", "mentions", 1.0, first_rec),
        (url_key(second), "arxiv:2401.12345", "mentions", 1.0, second_rec),
        (url_key(second), "arxiv:2403.00002", "mentions", 1.0, second_rec),
    }
    assert set(records(session, "arxiv")) == {"2401.12345", "2402.00001", "2403.00002"}


def test_b9_paper_with_an_arxiv_record_is_not_fetched(session: Session) -> None:
    seed(session, "arxiv", "2401.12345", {})
    post = "https://alpha.example/p/1"
    body = rss(
        item(
            post,
            "Known paper",
            description='<a href="https://arxiv.org/abs/2401.12345v3">paper</a>',
        )
    )
    calls = Calls()

    assert run(Web({A: ok(body)}), ALPHA, calls=calls) == 1

    assert calls.arxiv == []
    assert relations(session) == {
        (
            url_key(post),
            "arxiv:2401.12345",
            "mentions",
            1.0,
            blog_record_id(session, post),
        )
    }


def test_b9_paper_missing_on_arxiv_is_skipped_and_not_retried(
    session: Session,
) -> None:
    post = "https://alpha.example/p/1"
    body = rss(
        item(
            post,
            "Missing paper",
            description='<a href="https://arxiv.org/abs/2401.12345">paper</a>',
        )
    )
    first = Calls()

    assert run(Web({A: ok(body)}), ALPHA, entries={}, calls=first) == 1

    assert len(first.arxiv) == 1
    assert relations(session) == set()
    assert document(session, "arxiv:2401.12345") is None
    assert record(session, "blog", post) is not None

    second = Calls()
    assert run(Web({A: ok(body)}), ALPHA, seen_at=LATER, calls=second) == 0

    assert second.arxiv == []
    assert relations(session) == set()


# ---------------------------------------------------------------- B11 CHECKs


def test_b11_checks_accept_blog_values_and_still_reject_unknown_ones(
    session: Session,
) -> None:
    link = "https://alpha.example/p/1"
    upsert(
        session,
        DocumentIn(url_key(link), "article", "Post", link),
        RecordIn("blog", link, link, {}, {}),
        NOW,
    )
    seed_repo(session, repo_payload(101, "o/r"))
    post_id = document(session, url_key(link)).id
    repo_id = document(session, repo_key(101, "o/r")).id
    session.execute(
        insert(DocumentRelation).values(
            from_document_id=post_id,
            to_document_id=repo_id,
            relation_type="mentions",
            confidence=1.0,
        )
    )
    session.commit()

    for doc_type, source in (("blog", "blog"), ("article", "article")):
        with pytest.raises(IntegrityError), session.begin_nested():
            upsert(
                session,
                DocumentIn(f"bad:{doc_type}:{source}", doc_type, "t", "https://x"),
                RecordIn(source, f"bad:{doc_type}", "https://x", {}, {}),
                NOW,
            )
    with pytest.raises(IntegrityError), session.begin_nested():
        session.execute(
            insert(DocumentRelation).values(
                from_document_id=repo_id,
                to_document_id=post_id,
                relation_type="links",
                confidence=1.0,
            )
        )


# ---------------------------------------------------------------- B12 API


def test_b12_api_filters_blog_and_shows_mentions_both_ways(session: Session) -> None:
    post = "https://alpha.example/p/1"
    body = rss(
        item(post, "Post", description='<a href="https://github.com/o/r">code</a>')
    )
    run(
        Web({A: ok(body)}), ALPHA, repos={"/repos/o/r": (200, repo_payload(101, "o/r"))}
    )
    post_id = document(session, url_key(post)).id
    repo_id = document(session, repo_key(101, "o/r")).id

    with TestClient(app) as client:
        listed = client.get("/documents", params={"source": "blog"})
        post_detail = client.get(f"/documents/{post_id}")
        repo_detail = client.get(f"/documents/{repo_id}")

    assert listed.status_code == 200, listed.text
    items = listed.json()["items"]
    assert [(i["id"], i["type"], i["sources"]) for i in items] == [
        (post_id, "article", ["blog"])
    ]

    assert post_detail.status_code == 200, post_detail.text
    body_json = post_detail.json()
    assert [r["source"] for r in body_json["records"]] == ["blog"]
    assert [
        (r["relation_type"], r["direction"], r["confidence"], r["document"]["id"])
        for r in body_json["relations"]
    ] == [("mentions", "outgoing", 1.0, repo_id)]

    assert repo_detail.status_code == 200, repo_detail.text
    assert [
        (r["relation_type"], r["direction"], r["document"]["id"])
        for r in repo_detail.json()["relations"]
    ] == [("mentions", "incoming", post_id)]


def test_b12_trending_item_with_a_blog_source_is_served(session: Session) -> None:
    link = "https://alpha.example/p/9"
    now = session.scalar(select(func.now()))
    assert now is not None
    for seen_at, points in ((now - timedelta(hours=1), 30), (now, 50)):
        upsert(
            session,
            DocumentIn(
                url_key(link),
                "link",
                "HN title",
                link,
                published_at=now - timedelta(hours=2),
            ),
            RecordIn(
                "hackernews",
                "9999",
                "https://news.ycombinator.com/item?id=9999",
                {"url": link, "time": int((now - timedelta(hours=2)).timestamp())},
                {"points": points},
            ),
            seen_at,
        )
    session.commit()
    run(Web({A: ok(rss(item(link, "Blog title")))}), ALPHA)
    doc_id = document(session, url_key(link)).id
    trending.refresh()

    with TestClient(app) as client:
        response = client.get("/trending", params={"page_size": 100})

    assert response.status_code == 200, response.text
    found = {i["id"]: i for i in response.json()["items"]}
    assert doc_id in found
    assert "blog" in found[doc_id]["sources"]
    assert found[doc_id]["type"] == "article"


# ---------------------------------------------------------------- B13 flow


@contextmanager
def _client(events: list[Any], name: str) -> Iterator[str]:
    yield name
    events.append(f"close {name}")


def test_b13_flow_collects_then_refreshes_after_its_clients_close(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[Any] = []
    monkeypatch.setattr(blogs, "make_client", lambda: _client(events, "blogs"))
    monkeypatch.setattr(arxiv, "make_client", lambda: _client(events, "arxiv"))
    monkeypatch.setattr(
        flows.github, "make_client", lambda *a, **k: _client(events, "github")
    )

    def collect(
        blog_client: Any,
        arxiv_client: Any,
        github_client: Any,
        seen_at: datetime,
        *args: Any,
        **kwargs: Any,
    ) -> int:
        events.append(("collect", blog_client, arxiv_client, github_client))
        assert seen_at.tzinfo is UTC
        assert abs(datetime.now(UTC) - seen_at) < timedelta(minutes=1)
        return 5

    monkeypatch.setattr(blogs, "collect", collect)
    monkeypatch.setattr(flows.trending, "refresh", lambda: events.append("refresh"))

    assert flows.blogs_collect.fn() == 5

    assert events[0] == ("collect", "blogs", "arxiv", "github")
    assert sorted(events[1:4]) == ["close arxiv", "close blogs", "close github"]
    assert events[4:] == ["refresh"]
