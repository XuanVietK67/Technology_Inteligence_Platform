"""Pure canonical-key helpers and recognition of supported entity URLs."""

import re
from dataclasses import dataclass
from urllib.parse import unquote_plus, urlsplit, urlunsplit

_ARXIV_ID = r"(\d{4}\.\d{4,5})(?:v\d+)?"
_GITHUB_RESERVED = {"features", "topics", "orgs", "sponsors", "marketplace", "settings"}


def github_key(repo_id: int) -> str:
    return f"github:{repo_id}"


def arxiv_key(id: str) -> str:
    return f"arxiv:{re.sub(r'v\d+$', '', id)}"


def hn_key(item_id: int) -> str:
    return f"hn:{item_id}"


def normalize_url(url: str) -> str:
    parts = urlsplit(url)
    host = (parts.hostname or "").lower().removeprefix("www.")
    try:
        port = parts.port
    except ValueError:
        host = parts.netloc.lower()
    else:
        if port is not None and port not in {80, 443}:
            host = f"{host}:{port}"
    # Filter without re-encoding or reordering the remaining query parameters.
    query = "&".join(
        param
        for param in parts.query.split("&")
        if param and not unquote_plus(param.partition("=")[0]).startswith("utm_")
    )
    return urlunsplit(("https", host, parts.path.rstrip("/"), query, ""))


def url_key(url: str) -> str:
    return f"url:{normalize_url(url)}"


@dataclass(frozen=True)
class GitHubRepoRef:
    owner: str
    name: str


def key_for_url(url: str) -> str | GitHubRepoRef:
    normalized = normalize_url(url)
    parts = urlsplit(normalized)
    if parts.hostname in {"arxiv.org", "export.arxiv.org"}:
        match = re.fullmatch(rf"/(?:abs|pdf|html)/{_ARXIV_ID}(?:\.pdf)?", parts.path)
        if match:
            return arxiv_key(match.group(1))
    elif parts.hostname == "huggingface.co":
        match = re.fullmatch(rf"/papers/{_ARXIV_ID}(?:/.*)?", parts.path)
        if match:
            return arxiv_key(match.group(1))
    elif parts.hostname == "github.com":
        segments = parts.path.lstrip("/").lower().split("/")
        if len(segments) >= 2:
            owner, name = segments[0], segments[1].removesuffix(".git")
            if owner and name and owner not in _GITHUB_RESERVED:
                return GitHubRepoRef(owner, name)
    return f"url:{normalized}"
