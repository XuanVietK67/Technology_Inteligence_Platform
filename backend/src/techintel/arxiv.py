"""Batched arXiv ID lookup and Atom metadata parsing."""

import re
from typing import Any
from xml.etree import ElementTree as ET

import httpx

from techintel.keys import arxiv_key

_NS = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
_ENTRY_ID = re.compile(r"https?://arxiv\.org/abs/\d{4}\.\d{4,5}v\d+")


def make_client() -> httpx.Client:
    return httpx.Client(
        base_url="https://export.arxiv.org/api", timeout=60, follow_redirects=True
    )


def fetch(client: httpx.Client, ids: list[str]) -> dict[str, dict[str, Any]]:
    response = client.get(
        "/query", params={"id_list": ",".join(ids), "max_results": len(ids)}
    )
    response.raise_for_status()
    root = ET.fromstring(response.content)
    papers: dict[str, dict[str, Any]] = {}
    for entry in root.findall("atom:entry", _NS):
        entry_id = entry.findtext("atom:id", namespaces=_NS)
        if entry_id is None or not _ENTRY_ID.fullmatch(entry_id):
            continue
        pid = arxiv_key(entry_id.rsplit("/", 1)[-1]).removeprefix("arxiv:")
        if pid not in ids:
            continue
        primary = entry.find("arxiv:primary_category", _NS)
        papers[pid] = {
            "id": entry_id,
            **{
                field: entry.findtext(f"atom:{field}", namespaces=_NS)
                for field in ("title", "summary", "published", "updated")
            },
            "authors": [
                author.findtext("atom:name", namespaces=_NS)
                for author in entry.findall("atom:author", _NS)
            ],
            "categories": [
                category.get("term") for category in entry.findall("atom:category", _NS)
            ],
            "primary_category": primary.get("term") if primary is not None else None,
            **{
                field: entry.findtext(f"arxiv:{field}", namespaces=_NS)
                for field in ("comment", "doi", "journal_ref")
            },
        }
    return papers
