from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate, Paragraph
from reportlab.lib.styles import ParagraphStyle

from qpaper.style import (
    DEFAULT_TYPOGRAPHY,
    detect_typography,
    family_of,
    font_set,
)

ROOT = Path(__file__).resolve().parent.parent
STYLED = ROOT / "fixtures" / "demo_paper_styled.pdf"


def test_detects_font_size_leading_and_margins():
    typography = detect_typography(STYLED)
    assert typography.source == "pdf"
    assert typography.family == "times"
    assert abs(typography.body_size - 11.0) <= 0.6
    assert abs(typography.leading - 14.3) <= 0.8
    assert abs(typography.margin_left - 64.8) <= 2.0
    assert abs(typography.margin_right - 64.8) <= 2.0
    assert typography.columns == 1
    # A short paper must not turn its empty lower half into a bottom margin.
    assert typography.margin_bottom <= 100
    usable = typography.page_height - typography.margin_top - typography.margin_bottom
    assert usable > 0.6 * typography.page_height


def test_text_paper_uses_default_typography():
    typography = detect_typography(ROOT / "fixtures" / "demo_paper.txt")
    assert typography == DEFAULT_TYPOGRAPHY
    assert typography.source == "default"


def test_family_hint_strips_subset_prefix():
    assert family_of("ABCDEF+TimesNewRomanPSMT") == "times"
    assert family_of("XYZABC+Calibri") == "calibri"
    assert family_of("Arial-BoldMT") == "arial"
    assert family_of("UnknownFontX") == "times"


def test_font_set_reports_what_it_used():
    fonts = font_set("times")
    assert fonts.regular
    if fonts.embedded:
        assert "exact" in fonts.note
    else:  # pragma: no cover - only on machines without the TTF
        assert "built-in" in fonts.note


def _two_column_pdf(path: Path) -> Path:
    font = "Times-Roman"
    try:
        pdfmetrics.registerFont(TTFont("TwoCol", "C:/Windows/Fonts/times.ttf"))
        font = "TwoCol"
    except Exception:  # noqa: BLE001 - built-in fallback is fine
        pass
    style = ParagraphStyle("b", fontName=font, fontSize=10, leading=12)
    width, height = letter
    doc = BaseDocTemplate(str(path), pagesize=letter, title="Two columns")
    left_frame = Frame(72, 72, (width - 144 - 20) / 2, height - 144, leftPadding=0, rightPadding=0)
    right_frame = Frame(72 + (width - 144 - 20) / 2 + 20, 72, (width - 144 - 20) / 2, height - 144,
                        leftPadding=0, rightPadding=0)
    doc.addPageTemplates([PageTemplate(id="two", frames=[left_frame, right_frame])])
    sentence = (
        "Variational quantum circuits are trained by a classical optimizer that updates "
        "the gate parameters after each measurement of the cost function. "
    )
    doc.build([Paragraph(sentence * 60, style), Paragraph(sentence * 60, style)])
    return path


def test_detects_two_columns(tmp_path: Path):
    pdf = _two_column_pdf(tmp_path / "two.pdf")
    typography = detect_typography(pdf)
    assert typography.columns == 2
