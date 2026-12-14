"""Build a styled sample paper PDF, so the typography match can be tested.

Run: python tools/make_sample_pdf.py
Writes fixtures/demo_paper_styled.pdf (Times 11 pt, 0.9 in margins, one column).
"""

from __future__ import annotations

from pathlib import Path

from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer


def build(out: Path) -> Path:
    fonts = Path("C:/Windows/Fonts")
    regular = fonts / "times.ttf"
    bold = fonts / "timesbd.ttf"
    if regular.exists():
        pdfmetrics.registerFont(TTFont("Sample", str(regular)))
        pdfmetrics.registerFont(TTFont("Sample-Bold", str(bold)))
        family, family_bold = "Sample", "Sample-Bold"
    else:
        family, family_bold = "Times-Roman", "Times-Bold"

    body = ParagraphStyle(
        "body", fontName=family, fontSize=11, leading=14.3,
        alignment=TA_JUSTIFY, spaceAfter=6,
    )
    title_style = ParagraphStyle("title", fontName=family_bold, fontSize=18, leading=22, spaceAfter=10)
    heading = ParagraphStyle("h", fontName=family_bold, fontSize=11.5, leading=14, spaceBefore=6, spaceAfter=4)

    story = [
        Paragraph("Barren plateaus and depth-aware initialization", title_style),
        Paragraph("Abstract", heading),
        Paragraph(
            "Barren plateaus are regions where the variance of parameter gradients decays "
            "exponentially with circuit depth [1].",
            body,
        ),
        Paragraph(
            "Depth-aware initialization keeps the mean gradient magnitude informative in the "
            "shallow regime [2].",
            body,
        ),
        Paragraph("1 Introduction", heading),
        Paragraph(
            "Previous work reports that gradient variance decays linearly with circuit depth [1].",
            body,
        ),
        Paragraph(
            "Under this model the measured fidelity is 0.72 after 8 layers [3].",
            body,
        ),
        Paragraph("2 Conclusion", heading),
        Paragraph(
            "Depth-aware initialization is a practical step for shallow circuits [2].",
            body,
        ),
        Spacer(1, 8),
        Paragraph("References", heading),
        Paragraph(
            '[1] A. Demo and B. Sample, "Trainability of variational quantum circuits," '
            "Demo J. Quantum Inf., vol. 1, no. 1, pp. 1-10, 2023, doi: 10.5555/demo.2023.001.",
            body,
        ),
        Paragraph(
            '[2] C. Example, "Depth-aware initialization for variational circuits," 2024, '
            "arXiv:2401.00002.",
            body,
        ),
        Paragraph(
            '[3] D. Fixture, "Noise-aware simulation of variational circuits," '
            "Proc. Demo Conf. Quantum Comput., 2022, pp. 20-28, doi: 10.5555/demo.2022.003.",
            body,
        ),
    ]

    doc = BaseDocTemplate(
        str(out),
        pagesize=letter,
        leftMargin=64.8,
        rightMargin=64.8,
        topMargin=55,
        bottomMargin=58,
        title="Barren plateaus and depth-aware initialization",
    )
    width = letter[0] - 64.8 * 2
    height = letter[1] - 55 - 58
    doc.addPageTemplates(
        [PageTemplate(id="body", frames=[Frame(64.8, 58, width, height, leftPadding=0, rightPadding=0)])]
    )
    doc.build(story)
    return out


if __name__ == "__main__":
    target = build(Path("fixtures/demo_paper_styled.pdf"))
    print(f"wrote {target}")
