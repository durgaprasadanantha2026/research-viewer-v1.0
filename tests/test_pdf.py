from collections import Counter
from pathlib import Path

import pdfplumber
from pypdf import PdfReader

from qpaper.pipeline import produce_paper

ROOT = Path(__file__).resolve().parent.parent
STYLED = ROOT / "fixtures" / "demo_paper_styled.pdf"
TEXT_PAPER = ROOT / "fixtures" / "demo_paper.txt"
LIBRARY = ROOT / "fixtures" / "demo_library"


def build(tmp_path: Path):
    return produce_paper(STYLED, LIBRARY, tmp_path, engine="lexical")


def _uris(pdf: Path) -> list[str]:
    reader = PdfReader(str(pdf))
    found: list[str] = []
    for page in reader.pages:
        for annotation in page.get("/Annots") or []:
            obj = annotation.get_object()
            if obj.get("/Subtype") == "/Link":
                uri = (obj.get("/A") or {}).get("/URI")
                if uri:
                    found.append(str(uri))
    return found


def test_pdf_is_written_and_readable(tmp_path: Path):
    artifacts = build(tmp_path)
    assert artifacts.pdf.exists()
    assert artifacts.pdf.stat().st_size > 2000
    reader = PdfReader(str(artifacts.pdf))
    assert len(reader.pages) >= 1


def test_pdf_contains_the_paper_and_references(tmp_path: Path):
    artifacts = build(tmp_path)
    with pdfplumber.open(str(artifacts.pdf)) as pdf:
        text = "\n".join((page.extract_text() or "") for page in pdf.pages)
    assert artifacts.paper.title in text
    assert "References" in text
    assert "[1]" in text
    assert "[2]" in text


def test_pdf_citation_links_open_the_source_page(tmp_path: Path):
    artifacts = build(tmp_path)
    uris = _uris(artifacts.pdf)
    assert uris, "the PDF must carry clickable links"
    assert "https://arxiv.org/pdf/2401.00002#page=2" in uris
    assert "https://doi.org/10.5555/demo.2023.001" in uris


def test_pdf_keeps_the_source_font_size(tmp_path: Path):
    artifacts = build(tmp_path)
    target = round(artifacts.typography.body_size, 1)
    with pdfplumber.open(str(artifacts.pdf)) as pdf:
        chars = [char for page in pdf.pages for char in page.chars]
    sizes = Counter(round(float(char["size"]), 1) for char in chars)
    assert sizes[target] > 100, "the body text must use the source size"
    titles = [size for size in sizes if size >= artifacts.typography.title_size - 0.5]
    assert titles, "the title must be larger than the body"
    assert any("times" in str(char["fontname"]).lower() for char in chars)


def test_pdf_has_no_missing_glyphs(tmp_path: Path):
    artifacts = build(tmp_path)
    with pdfplumber.open(str(artifacts.pdf)) as pdf:
        text = "\n".join((page.extract_text() or "") for page in pdf.pages)
    assert "\u0000" not in text


def test_text_paper_builds_with_default_typography(tmp_path: Path):
    artifacts = produce_paper(TEXT_PAPER, LIBRARY, tmp_path, engine="lexical")
    assert artifacts.pdf.exists()
    assert artifacts.typography.source == "default"
    with pdfplumber.open(str(artifacts.pdf)) as pdf:
        text = "\n".join((page.extract_text() or "") for page in pdf.pages)
    assert "References" in text
    assert "src-grover" not in text
