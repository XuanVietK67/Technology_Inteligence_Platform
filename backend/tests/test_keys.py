"""Canonical key and URL normalization rules (no database)."""

import pytest

from techintel.keys import (
    GitHubRepoRef,
    arxiv_key,
    github_key,
    hn_key,
    key_for_url,
    normalize_url,
    url_key,
)


def test_github_key_uses_numeric_id() -> None:
    assert github_key(12345) == "github:12345"


def test_hn_key_uses_item_id() -> None:
    assert hn_key(42) == "hn:42"


def test_arxiv_key_plain_id() -> None:
    assert arxiv_key("2401.12345") == "arxiv:2401.12345"


def test_arxiv_key_drops_version() -> None:
    assert arxiv_key("2401.12345v2") == "arxiv:2401.12345"


def test_normalize_url_upgrades_http_to_https() -> None:
    assert normalize_url("http://example.com/a") == "https://example.com/a"


def test_normalize_url_lowercases_host() -> None:
    assert normalize_url("https://Example.COM/Path") == "https://example.com/Path"


def test_normalize_url_drops_fragment() -> None:
    assert normalize_url("https://example.com/a#section") == "https://example.com/a"


def test_normalize_url_drops_utm_params() -> None:
    assert (
        normalize_url("https://example.com/a?utm_source=x&utm_medium=y")
        == "https://example.com/a"
    )


def test_normalize_url_keeps_other_query_params() -> None:
    assert (
        normalize_url("https://example.com/a?id=7&utm_source=x&ref=home")
        == "https://example.com/a?id=7&ref=home"
    )


def test_normalize_url_drops_trailing_slash() -> None:
    assert normalize_url("https://example.com/a/") == "https://example.com/a"


def test_normalize_url_drops_trailing_slash_on_bare_host() -> None:
    assert normalize_url("https://example.com/") == "https://example.com"


def test_normalize_url_drops_www() -> None:
    assert normalize_url("https://www.example.com/a") == "https://example.com/a"


def test_normalize_url_drops_default_port_443() -> None:
    assert normalize_url("https://example.com:443/a") == "https://example.com/a"


def test_normalize_url_drops_default_port_80() -> None:
    assert normalize_url("http://example.com:80/a") == "https://example.com/a"


def test_normalize_url_keeps_non_default_port() -> None:
    assert normalize_url("https://example.com:8080/a") == "https://example.com:8080/a"


def test_url_key_prefixes_normalized_url() -> None:
    assert url_key("http://WWW.Example.com/a/#x") == "url:https://example.com/a"


@pytest.mark.parametrize(
    "url",
    [
        "https://arxiv.org/abs/2401.12345",
        "https://arxiv.org/pdf/2401.12345",
        "https://arxiv.org/pdf/2401.12345.pdf",
        "https://arxiv.org/html/2401.12345",
        "https://arxiv.org/abs/2401.12345v2",
        "https://export.arxiv.org/abs/2401.12345",
        "https://www.arxiv.org/abs/2401.12345",
    ],
)
def test_key_for_url_arxiv_variants(url: str) -> None:
    assert key_for_url(url) == "arxiv:2401.12345"


def test_key_for_url_arxiv_four_digit_sequence() -> None:
    assert key_for_url("https://arxiv.org/abs/2101.0001") == "arxiv:2101.0001"


def test_key_for_url_arxiv_old_style_id_falls_back_to_url() -> None:
    assert (
        key_for_url("https://arxiv.org/abs/hep-th/9901001")
        == "url:https://arxiv.org/abs/hep-th/9901001"
    )


def test_key_for_url_huggingface_papers() -> None:
    assert key_for_url("https://huggingface.co/papers/2401.12345") == (
        "arxiv:2401.12345"
    )


def test_key_for_url_github_root() -> None:
    assert key_for_url("https://github.com/octocat/hello") == GitHubRepoRef(
        "octocat", "hello"
    )


def test_key_for_url_github_deep_path() -> None:
    assert key_for_url("https://github.com/octocat/hello/issues/3") == GitHubRepoRef(
        "octocat", "hello"
    )


def test_key_for_url_github_strips_git_suffix() -> None:
    assert key_for_url("https://github.com/octocat/hello.git") == GitHubRepoRef(
        "octocat", "hello"
    )


def test_key_for_url_github_lowercases() -> None:
    assert key_for_url("https://github.com/OctoCat/Hello") == GitHubRepoRef(
        "octocat", "hello"
    )


def test_key_for_url_github_owner_only_falls_back_to_url() -> None:
    assert key_for_url("https://github.com/octocat") == "url:https://github.com/octocat"


@pytest.mark.parametrize(
    "owner", ["features", "topics", "orgs", "sponsors", "marketplace", "settings"]
)
def test_key_for_url_github_reserved_owner_falls_back_to_url(owner: str) -> None:
    assert key_for_url(f"https://github.com/{owner}/thing") == (
        f"url:https://github.com/{owner}/thing"
    )


def test_key_for_url_ordinary_url() -> None:
    assert (
        key_for_url("http://www.example.com/post/?utm_source=x")
        == "url:https://example.com/post"
    )


def test_github_repo_ref_is_frozen() -> None:
    ref = GitHubRepoRef("a", "b")
    with pytest.raises(AttributeError):
        ref.owner = "c"  # type: ignore[misc]
