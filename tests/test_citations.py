from pathlib import Path

from qcompare.library import load_library
from qcompare.models import Source, Tier
from qpaper.citations import (
    build_citations,
    domain_of,
    link_target,
    page_url,
    resolve_url,
)

ROOT = Path(__file__).resolve().parent.parent
LIBRARY = load_library(ROOT / "fixtures" / "demo_library")


def test_doi_link_when_no_url():
    source = Source(id="s", title="T", doi="10.5555/x.2023.1", tier=Tier.PEER_REVIEWED)
    assert resolve_url(source) == "https://doi.org/10.5555/x.2023.1"


def test_url_wins_over_doi():
    source = Source(id="s", title="T", doi="10.1/x", url="https://example.org/paper.pdf")
    assert resolve_url(source) == "https://example.org/paper.pdf"


def test_arxiv_page_deep_link():
    url = "https://arxiv.org/abs/2401.00002"
    assert page_url(url, 4) == "https://arxiv.org/pdf/2401.00002#page=4"


def test_pdf_page_deep_link():
    assert page_url("https://example.org/paper.pdf", 3) == "https://example.org/paper.pdf#page=3"


def test_doi_has_no_page_deep_link():
    assert page_url("https://doi.org/10.5555/x", 3) is None


def test_domain_strips_www_and_scheme():
    assert domain_of("https://www.arxiv.org/abs/1") == "arxiv.org"
    assert domain_of(None) == ""


def test_build_citations_numbers_and_links():
    citations = build_citations(["src-trainability", "src-initialization"], LIBRARY, {"src-initialization": 2})
    assert [c.number for c in citations] == [1, 2]
    assert citations[0].url.startswith("https://doi.org/")
    assert citations[0].page_url is None
    assert citations[1].page_url == "https://arxiv.org/pdf/2401.00002#page=2"
    assert link_target(citations[1]).endswith("#page=2")


def test_unknown_source_raises():
    try:
        build_citations(["nope"], LIBRARY)
    except ValueError as exc:
        assert "nope" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("expected ValueError")
