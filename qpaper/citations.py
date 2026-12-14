"""Citation records: the link a reader clicks and the colour of its chip."""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse

from qcompare.library import Library
from qcompare.models import Source

PALETTE = (
    "#1a73e8",
    "#188038",
    "#d93025",
    "#8430ce",
    "#b06000",
    "#0b8043",
    "#3949ab",
)


@dataclass(frozen=True)
class Citation:
    number: int
    source: Source
    page: int | None
    url: str | None
    page_url: str | None
    domain: str
    colour: str


def domain_of(url: str | None) -> str:
    if not url:
        return ""
    host = urlparse(url).netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    return host


def resolve_url(source: Source) -> str | None:
    if source.url:
        return source.url
    if source.doi:
        return f"https://doi.org/{source.doi}"
    return None


def page_url(url: str | None, page: int | None) -> str | None:
    """Deep link to one page of the paper, when the host supports it."""
    if not url or not page:
        return None
    if "arxiv.org/abs/" in url:
        pdf_url = url.replace("/abs/", "/pdf/")
        return f"{pdf_url}#page={page}"
    if url.lower().endswith(".pdf"):
        return f"{url}#page={page}"
    return None


def colour_for(text: str) -> str:
    total = sum(ord(char) for char in text) if text else 0
    return PALETTE[total % len(PALETTE)]


def build_citations(
    ordered_ids: list[str],
    library: Library,
    pages: dict[str, int | None] | None = None,
) -> tuple[Citation, ...]:
    pages = pages or {}
    citations: list[Citation] = []
    for number, source_id in enumerate(ordered_ids, start=1):
        doc = library.by_id(source_id)
        if doc is None:
            raise ValueError(f"cited source not in library: {source_id}")
        source = doc.source
        url = resolve_url(source)
        page = pages.get(source_id)
        citations.append(
            Citation(
                number=number,
                source=source,
                page=page,
                url=url,
                page_url=page_url(url, page),
                domain=domain_of(url) or source.venue.lower() or "source",
                colour=colour_for(source.id),
            )
        )
    return tuple(citations)


def page_hint(citation: Citation) -> str:
    if citation.page:
        return f"page {citation.page}"
    return "full paper"


def link_target(citation: Citation) -> str | None:
    """Where a click should land: the exact page when possible."""
    return citation.page_url or citation.url


def initials(value: str) -> str:
    letters = re.findall(r"[A-Za-z]", value)
    return (letters[0] if letters else "?").upper()
