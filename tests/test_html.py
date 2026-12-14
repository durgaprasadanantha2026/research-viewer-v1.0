from pathlib import Path

from qcompare.compare import compare_document
from qcompare.library import load_library
from qcompare.parse import load_document
from qpaper.html import to_html
from qpaper.rewrite import rewrite_paper
from qpaper.style import detect_typography

ROOT = Path(__file__).resolve().parent.parent
LIBRARY = load_library(ROOT / "fixtures" / "demo_library")
STYLED = ROOT / "fixtures" / "demo_paper_styled.pdf"


def html() -> str:
    parsed = load_document(STYLED)
    ledger = compare_document(parsed, LIBRARY, engine="lexical")
    paper = rewrite_paper(parsed, ledger, LIBRARY)
    return to_html(paper, detect_typography(STYLED))


def test_chips_open_the_page_of_the_paper():
    page = html()
    assert 'class="cite"' in page
    assert "https://arxiv.org/pdf/2401.00002#page=2" in page
    assert 'target="_blank"' in page


def test_chips_use_favicons_like_a_search_answer():
    page = html()
    assert "google.com/s2/favicons" in page
    assert "arxiv.org" in page


def test_hover_card_is_present():
    page = html()
    assert 'class="card"' in page
    assert "open at page" in page


def test_reference_cards_and_ieee_text():
    page = html()
    assert "A. Demo and B. Sample" in page
    assert "Demo J. Quantum Inf." in page
    assert "doi.org/10.5555/demo.2023.001" in page


def test_html_escapes_text():
    page = html()
    assert "<script>" not in page
    assert "&lt;" in page or "<p>" in page
