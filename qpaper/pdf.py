"""Build the revised paper as a PDF with linked citation chips and source cards."""

from __future__ import annotations

import re
from html import escape
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    KeepTogether,
    NextPageTemplate,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from .citations import Citation, link_target
from .ieee import format_reference
from .rewrite import RewrittenPaper
from .style import FontSet, Typography, font_set

MARKER = re.compile(r"\[(\d+)\]")
MATH_BLOCK = re.compile(r"\$\$(.+?)\$\$", re.S)
INLINE_MATH = re.compile(r"(?<!\$)\$(?!\$)(.+?)(?<!\$)\$(?!\$)", re.S)
MATH_SYMBOLS = (
    ("\\prod", "∏"),
    ("\\partial", "∂"),
    ("\\theta", "θ"),
    ("\\pi", "π"),
    ("\\varepsilon", "ε"),
    ("\\sigma", "σ"),
    ("\\le", "≤"),
    ("\\ge", "≥"),
    ("\\langle", "<"),
    ("\\rangle", ">"),
    ("\\dots", "…"),
    ("\\cdots", "…"),
    ("\\dagger", "†"),
    ("\\star", "*"),
    ("\\log", "log"),
    ("\\infty", "∞"),
    ("\\blacksquare", ""),
)


def _plain_math(body: str) -> str:
    """Turn a LaTeX equation into readable text for a PDF paragraph."""
    text = body
    # Drop the font wrappers first, so \frac can see through them.
    for _ in range(4):
        text = re.sub(r"\\(?:mathrm|text|mathcal|mathbb)\{([^{}]*)\}", r"\1", text)
    for _ in range(6):
        text = re.sub(r"\\frac\{([^{}]*)\}\{([^{}]*)\}", r"(\1)/(\2)", text)
    text = re.sub(r"\\(?:left|right)", "", text)
    text = re.sub(r"\\(?:qquad|quad)", "   ", text)
    text = re.sub(r"\\[,;:!]", " ", text)
    for old, new in MATH_SYMBOLS:
        text = text.replace(old, new)
    text = re.sub(r"\\[A-Za-z]+", "", text)
    text = text.replace("$", "").replace("{", "").replace("}", "")
    return re.sub(r"\s+", " ", text).strip()
INK = "#1f1f1f"
LINK = "#1a56db"
MUTED = "#5f6368"
CHIP_BG = "#eaf1fb"
CARD_BG = "#fbfcfe"
CARD_LINE = "#e3e6ea"


class PdfError(RuntimeError):
    """Raised when the PDF cannot be built."""


def register_fonts(typography: Typography) -> tuple[dict[str, str], FontSet]:
    fonts = font_set(typography.family)
    if fonts.embedded:
        mapping = {
            "regular": "Body",
            "bold": "Body-Bold",
            "italic": "Body-Italic",
            "bold_italic": "Body-BoldItalic",
        }
        paths = {
            "regular": fonts.regular,
            "bold": fonts.bold,
            "italic": fonts.italic,
            "bold_italic": fonts.bold_italic,
        }
        for key, name in mapping.items():
            try:
                pdfmetrics.registerFont(TTFont(name, paths[key]))
            except Exception as exc:  # noqa: BLE001 - keep going with a fallback
                raise PdfError(f"cannot load font {paths[key]}: {exc}") from exc
        pdfmetrics.registerFontFamily(
            "Body",
            normal="Body",
            bold="Body-Bold",
            italic="Body-Italic",
            boldItalic="Body-BoldItalic",
        )
        return mapping, fonts
    mapping = {
        "regular": fonts.regular,
        "bold": fonts.bold,
        "italic": fonts.italic,
        "bold_italic": fonts.bold_italic,
    }
    pdfmetrics.registerFontFamily(
        fonts.regular,
        normal=fonts.regular,
        bold=fonts.bold,
        italic=fonts.italic,
        boldItalic=fonts.bold_italic,
    )
    return mapping, fonts


def _link(url: str | None) -> str:
    return escape(url, {'"': "&quot;"}) if url else ""


def _tint(colour: str, amount: float = 0.9) -> str:
    """Mix a colour with white, so a chip can carry its source colour lightly."""
    value = colour.lstrip("#")
    if len(value) != 6:
        return CHIP_BG
    red, green, blue = (int(value[i : i + 2], 16) for i in (0, 2, 4))
    mixed = tuple(round(channel + (255 - channel) * amount) for channel in (red, green, blue))
    return "#{:02x}{:02x}{:02x}".format(*mixed)


def _chip_html(markers: re.Match[str], by_number: dict[int, Citation]) -> str:
    number = int(markers.group(1))
    citation = by_number.get(number)
    if citation is None:
        return markers.group(0)
    target = link_target(citation)
    label = f"[{number}]"
    background = _tint(citation.colour) if citation else CHIP_BG
    if not target:
        return f'<font backColor="{background}" color="{LINK}">{label}</font>'
    return (
        f'<a href="{_link(target)}" color="{LINK}">'
        f'<font backColor="{background}">{label}</font></a>'
    )


def _body_html(text: str, by_number: dict[int, Citation]) -> str:
    formulas: list[str] = []

    def stash(match: re.Match[str]) -> str:
        formulas.append(_plain_math(match.group(1)))
        return f"\u0001{len(formulas) - 1}\u0001"

    staged = MATH_BLOCK.sub(stash, text)
    staged = INLINE_MATH.sub(stash, staged)
    escaped = escape(staged, quote=False)
    escaped = MARKER.sub(lambda match: _chip_html(match, by_number), escaped)
    for index, formula in enumerate(formulas):
        escaped = escaped.replace(f"\u0001{index}\u0001", f"<i>{escape(formula, quote=False)}</i>")
    return escaped


def _citation_card(citation: Citation, width: float, body_size: float) -> Table:
    source = citation.source
    reference = format_reference(source)
    title = source.title.strip().rstrip(".")
    quoted = f'"{escape(title, quote=False)}"'
    href = link_target(citation) or citation.url or ""
    reference = escape(reference, quote=False)
    if href:
        escaped_title = escape(title, quote=False).replace('"', "&quot;")
        reference = reference.replace(
            f'"{escaped_title}"',
            f'"<a href="{_link(href)}" color="{LINK}">{escaped_title}</a>"',
            1,
        )
    reference = f"<b>[{citation.number}]</b> " + reference

    meta = f'<font color="{MUTED}" size="{body_size - 1.5:g}">{escape(citation.domain)}'
    if citation.page:
        meta += f" · page {citation.page}"
    if href:
        label = f"open at page {citation.page}" if citation.page_url else "open paper"
        meta += f' · <a href="{_link(href)}" color="{LINK}">{escape(label)}</a>'
    meta += "</font>"

    content = Paragraph(
        reference,
        ParagraphStyle(
            "card",
            fontName="Body",
            fontSize=body_size - 1.5,
            leading=(body_size - 1.5) * 1.35,
            textColor=colors.HexColor(INK),
            alignment=TA_LEFT,
            splitLongWords=1,
        ),
    )
    content_block = [content, Spacer(1, 2), Paragraph(meta, _micro_style(body_size))]

    table = Table(
        [[
            Paragraph(
                f'<font color="{citation.colour}">■</font>',
                ParagraphStyle("dot", fontName="Body", fontSize=body_size + 1, leading=body_size + 2),
            ),
            content_block,
        ]],
        colWidths=[body_size + 4, width - body_size - 4],
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(CARD_BG)),
                ("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor(CARD_LINE)),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return table


def _micro_style(body_size: float) -> ParagraphStyle:
    return ParagraphStyle(
        "micro",
        fontName="Body",
        fontSize=body_size - 1.5,
        leading=(body_size - 1.5) * 1.3,
        textColor=colors.HexColor(MUTED),
        alignment=TA_LEFT,
        splitLongWords=1,
    )


def _styles(typography: Typography) -> dict[str, ParagraphStyle]:
    return {
        "title": ParagraphStyle(
            "title",
            fontName="Body-Bold",
            fontSize=typography.title_size,
            leading=typography.title_size * 1.2,
            textColor=colors.HexColor(INK),
            spaceAfter=6,
        ),
        "heading": ParagraphStyle(
            "heading",
            fontName="Body-Bold",
            fontSize=typography.heading_size,
            leading=typography.heading_size * 1.3,
            textColor=colors.HexColor(INK),
            spaceBefore=10,
            spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "body",
            fontName="Body",
            fontSize=typography.body_size,
            leading=typography.leading,
            textColor=colors.HexColor(INK),
            alignment=TA_JUSTIFY,
            spaceAfter=typography.body_size * 0.45,
        ),
        "reference-heading": ParagraphStyle(
            "reference-heading",
            fontName="Body-Bold",
            fontSize=typography.heading_size,
            leading=typography.heading_size * 1.3,
            textColor=colors.HexColor(INK),
            spaceBefore=14,
            spaceAfter=6,
        ),
    }


class _PaperDoc(BaseDocTemplate):
    def __init__(self, path: str, typography: Typography, title: str, footer_note: str):
        self.typography = typography
        self.footer_note = footer_note
        super().__init__(
            path,
            pagesize=(typography.page_width, typography.page_height),
            leftMargin=typography.margin_left,
            rightMargin=typography.margin_right,
            topMargin=typography.margin_top,
            bottomMargin=typography.margin_bottom,
            title=title,
            author="Quantum Research Copilot",
            subject="Revised paper with verified citations",
            creator="qpaper",
        )

    def _footer(self, canvas, doc) -> None:
        canvas.saveState()
        canvas.setFont("Body", max(6.5, self.typography.body_size - 3))
        canvas.setFillColor(colors.HexColor(MUTED))
        canvas.drawString(
            self.typography.margin_left,
            max(18, self.typography.margin_bottom / 2),
            self.footer_note,
        )
        canvas.drawRightString(
            doc.pagesize[0] - self.typography.margin_right,
            max(18, self.typography.margin_bottom / 2),
            f"p. {doc.page}",
        )
        canvas.restoreState()


def build_pdf(
    paper: RewrittenPaper,
    typography: Typography,
    path: str | Path,
    edition: str = "Revised edition",
    note: str = "Revised with verified sources. Numbers mark citations; each source card opens the paper.",
) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    mapping, fonts = register_fonts(typography)
    styles = _styles(typography)
    by_number = {citation.number: citation for citation in paper.citations}

    page_width = typography.page_width
    page_height = typography.page_height
    left = typography.margin_left
    right = typography.margin_right
    top = typography.margin_top
    bottom = typography.margin_bottom
    full_width = page_width - left - right
    gutter = 18.0 if typography.columns == 2 else 0.0
    column_width = (full_width - gutter) / 2 if typography.columns == 2 else full_width

    title_paragraph = Paragraph(escape(paper.title or "Untitled paper"), styles["title"])
    title_height = title_paragraph.wrap(full_width, page_height)[1] + 6

    footer_note = f"{edition} · typography from the source paper ({fonts.note})"
    doc = _PaperDoc(str(out), typography, paper.title or "Revised paper", footer_note)

    if typography.columns == 2:
        title_frame = Frame(left, page_height - top - title_height, full_width, title_height, id="title")
        body_top = page_height - top - title_height - 10
        body_height = body_top - bottom
        first_left = Frame(left, bottom, column_width, body_height, id="c1", leftPadding=0, rightPadding=0)
        first_right = Frame(
            left + column_width + gutter, bottom, column_width, body_height, id="c2",
            leftPadding=0, rightPadding=0,
        )
        doc.addPageTemplates(
            [
                PageTemplate(id="first", frames=[title_frame, first_left, first_right], onPage=doc._footer),
                PageTemplate(
                    id="rest",
                    frames=[
                        Frame(left, bottom, column_width, page_height - top - bottom, id="r1"),
                        Frame(
                            left + column_width + gutter, bottom, column_width,
                            page_height - top - bottom, id="r2",
                        ),
                    ],
                    onPage=doc._footer,
                ),
            ]
        )
    else:
        doc.addPageTemplates(
            [
                PageTemplate(
                    id="first",
                    frames=[
                        Frame(
                            left, bottom, full_width, page_height - top - bottom, id="body",
                            leftPadding=0, rightPadding=0,
                        )
                    ],
                    onPage=doc._footer,
                )
            ]
        )

    story: list = [NextPageTemplate("rest")] if typography.columns == 2 else []
    story.append(title_paragraph)
    story.append(Spacer(1, 2))
    story.append(
        Paragraph(
            f'<font color="{MUTED}" size="{max(7.5, typography.body_size - 2):g}">'
            f"{note}</font>",
            styles["body"],
        )
    )
    story.append(Spacer(1, 6))

    for section in paper.sections:
        story.append(Paragraph(escape(section.title), styles["heading"]))
        for paragraph in section.paragraphs:
            story.append(Paragraph(_body_html(paragraph, by_number), styles["body"]))

    if paper.citations:
        heading = Paragraph("References", styles["reference-heading"])
        cards = [
            _citation_card(citation, column_width - 1, typography.body_size)
            for citation in paper.citations
        ]
        story.append(KeepTogether([heading, cards[0]]))
        for card in cards[1:]:
            story.append(Spacer(1, 4))
            story.append(card)

    try:
        doc.build(story)
    except Exception as exc:  # noqa: BLE001 - a font or layout problem must be reported clearly
        raise PdfError(f"cannot build PDF: {exc}") from exc
    return out


__all__ = ["build_pdf", "register_fonts", "PdfError"]
