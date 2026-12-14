"""Read font, size, spacing, margins and column count from the source paper."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from statistics import median

# Common PostScript names -> a family key. Subset prefixes (ABCDEF+) are removed.
FAMILY_HINTS = (
    ("times", "times"),
    ("nimbusroman", "times"),
    ("liberationserif", "times"),
    ("georgia", "georgia"),
    ("cambria", "cambria"),
    ("garamond", "garamond"),
    ("palatino", "palatino"),
    ("arial", "arial"),
    ("helvetica", "arial"),
    ("liberationsans", "arial"),
    ("calibri", "calibri"),
    ("segoe", "segoe"),
    ("verdana", "verdana"),
    ("courier", "consolas"),
    ("consolas", "consolas"),
    ("mono", "consolas"),
)

WINDOWS_FONTS = Path("C:/Windows/Fonts")

FONT_FILES: dict[str, tuple[str, str, str, str]] = {
    "times": ("times.ttf", "timesbd.ttf", "timesi.ttf", "timesbi.ttf"),
    "arial": ("arial.ttf", "arialbd.ttf", "ariali.ttf", "arialbi.ttf"),
    "calibri": ("calibri.ttf", "calibrib.ttf", "calibrii.ttf", "calibriz.ttf"),
    "cambria": ("cambria.ttc", "cambriab.ttf", "cambriai.ttf", "cambriaz.ttf"),
    "georgia": ("georgia.ttf", "georgiab.ttf", "georgiai.ttf", "georgiaz.ttf"),
    "garamond": ("gara.ttf", "garabd.ttf", "garait.ttf", "garabi.ttf"),
    "palatino": ("pala.ttf", "palab.ttf", "palai.ttf", "palabi.ttf"),
    "segoe": ("segoeui.ttf", "segoeuib.ttf", "segoeuii.ttf", "segoeuiz.ttf"),
    "verdana": ("verdana.ttf", "verdanab.ttf", "verdanai.ttf", "verdanaz.ttf"),
    "consolas": ("consola.ttf", "consolab.ttf", "consolai.ttf", "consolaz.ttf"),
}

BUILTIN_FALLBACK: dict[str, tuple[str, str, str, str]] = {
    "serif": ("Times-Roman", "Times-Bold", "Times-Italic", "Times-BoldItalic"),
    "sans": ("Helvetica", "Helvetica-Bold", "Helvetica-Oblique", "Helvetica-BoldOblique"),
    "mono": ("Courier", "Courier-Bold", "Courier-Oblique", "Courier-BoldOblique"),
}

SERIF_FAMILIES = {"times", "georgia", "cambria", "garamond", "palatino"}


@dataclass(frozen=True)
class FontSet:
    family: str
    regular: str
    bold: str
    italic: str
    bold_italic: str
    embedded: bool
    note: str


@dataclass(frozen=True)
class Typography:
    page_width: float
    page_height: float
    margin_left: float
    margin_right: float
    margin_top: float
    margin_bottom: float
    body_size: float
    leading: float
    body_font_name: str
    family: str
    columns: int
    title_size: float
    heading_size: float
    source: str = "default"

    def describe(self) -> str:
        return (
            f"{self.family} {self.body_size:g} pt, leading {self.leading:g}, "
            f"{self.columns} column(s), margins {self.margin_left:.0f}/{self.margin_right:.0f} pt"
        )


DEFAULT_TYPOGRAPHY = Typography(
    page_width=612.0,
    page_height=792.0,
    margin_left=72.0,
    margin_right=72.0,
    margin_top=72.0,
    margin_bottom=72.0,
    body_size=10.0,
    leading=12.0,
    body_font_name="Times-Roman",
    family="times",
    columns=1,
    title_size=17.0,
    heading_size=11.5,
    source="default",
)


def family_of(pdf_font_name: str) -> str:
    """Map a PDF font name such as 'ABCDEF+TimesNewRomanPSMT' to a family key."""
    name = pdf_font_name.split("+")[-1].lower().replace("-", "").replace(" ", "")
    for hint, family in FAMILY_HINTS:
        if hint in name:
            return family
    return "times"


def font_set(family: str) -> FontSet:
    """Resolve a family to real font files, or to a built-in fallback."""
    files = FONT_FILES.get(family)
    if files and all((WINDOWS_FONTS / name).exists() for name in files):
        names = tuple(str(WINDOWS_FONTS / name) for name in files)
        return FontSet(family, *names, embedded=True, note=f"exact font files for {family}")
    fallback = "serif" if family in SERIF_FAMILIES else "mono" if family == "consolas" else "sans"
    builtin = BUILTIN_FALLBACK[fallback]
    return FontSet(
        family,
        *builtin,
        embedded=False,
        note=f"{family} not available, used built-in {builtin[0]}",
    )


def _body_size(chars) -> float:
    counter: Counter[float] = Counter()
    for char in chars:
        if char.get("size"):
            counter[round(float(char["size"]) * 2) / 2] += 1
    return counter.most_common(1)[0][0] if counter else DEFAULT_TYPOGRAPHY.body_size


def _body_font(chars, size: float) -> str:
    counter: Counter[str] = Counter()
    for char in chars:
        if char.get("size") and abs(float(char["size"]) - size) <= 0.6 and char.get("fontname"):
            counter[str(char["fontname"])] += 1
    return counter.most_common(1)[0][0] if counter else "Times-Roman"


def _lines(chars) -> list[list[dict]]:
    by_top: dict[int, list[dict]] = {}
    for char in chars:
        key = int(round(float(char.get("top", 0))))
        by_top.setdefault(key, []).append(char)
    return [by_top[key] for key in sorted(by_top)]


def _leading(chars, body_size: float) -> float:
    lines = _lines(chars)
    gaps: list[float] = []
    for first, second in zip(lines, lines[1:]):
        top_first = min(float(c["top"]) for c in first)
        top_second = min(float(c["top"]) for c in second)
        gap = top_second - top_first
        if 0.9 * body_size < gap < 2.6 * body_size:
            gaps.append(round(gap, 1))
    if not gaps:
        return round(body_size * 1.2, 2)
    counts = Counter(gaps)
    # The leading is the smallest line gap that repeats. Bigger gaps are
    # paragraph breaks, not line spacing.
    repeated = sorted(gap for gap, count in counts.items() if count >= 2 and gap >= body_size * 0.95)
    if repeated:
        return round(repeated[0], 1)
    return round(counts.most_common(1)[0][0], 1)


def _columns(chars, width: float) -> int:
    starts = sorted(float(c["x0"]) for c in chars)
    if len(starts) < 40:
        return 1
    middle = width / 2
    left = sum(1 for x in starts if x < middle - 0.05 * width)
    right = sum(1 for x in starts if x > middle + 0.05 * width)
    if left < 0.25 * len(starts) or right < 0.25 * len(starts):
        return 1
    band = [x for x in starts if middle - 0.03 * width <= x <= middle + 0.03 * width]
    return 2 if len(band) < 0.05 * len(starts) else 1


def detect_typography(path: str | Path) -> Typography:
    """Read typography from a PDF. Falls back to defaults for text papers."""
    file = Path(path)
    if file.suffix.lower() != ".pdf":
        return DEFAULT_TYPOGRAPHY
    try:
        import pdfplumber
    except ImportError:  # pragma: no cover - dependency is declared
        return DEFAULT_TYPOGRAPHY

    chars: list[dict] = []
    first_page_chars: list[dict] = []
    try:
        with pdfplumber.open(str(file)) as pdf:
            page_count = len(pdf.pages)
            for index in range(min(3, page_count)):
                page = pdf.pages[index]
                page_chars = page.chars or []
                chars.extend(page_chars)
                if index == 0:
                    first_page_chars = page_chars
                    width = float(page.width)
                    height = float(page.height)
            if not chars:
                return DEFAULT_TYPOGRAPHY
            body_size = _body_size(chars)
            body_font = _body_font(chars, body_size)
            left = min(float(c["x0"]) for c in chars)
            right = width - max(float(c["x1"]) for c in chars)
            top = min(float(c["top"]) for c in chars)
            bottom = height - max(float(c["bottom"]) for c in chars)
            # A short paper ends far above the page edge. Do not read that gap
            # as a bottom margin, or the new page gets a tiny text frame.
            if bottom > 0.2 * height:
                bottom = top
            left = min(max(left, 24.0), 0.25 * width)
            right = min(max(right, 24.0), 0.25 * width)
            top = min(max(top, 24.0), 0.2 * height)
            bottom = min(max(bottom, 24.0), 0.2 * height)
            columns = _columns(chars, width)
            sizes = [float(c["size"]) for c in first_page_chars if c.get("size")]
            title_size = round(max(sizes), 1) if sizes else body_size * 1.6
            if title_size <= body_size * 1.3:
                title_size = round(body_size * 1.6, 1)
            heading_size = round(min(title_size - 1.0, body_size * 1.2), 1)
            if heading_size <= body_size:
                heading_size = round(body_size * 1.15, 1)
            return Typography(
                page_width=round(width, 1),
                page_height=round(height, 1),
                margin_left=round(max(left, 8.0), 1),
                margin_right=round(max(right, 8.0), 1),
                margin_top=round(max(top, 8.0), 1),
                margin_bottom=round(max(bottom, 8.0), 1),
                body_size=body_size,
                leading=_leading(chars, body_size),
                body_font_name=body_font,
                family=family_of(body_font),
                columns=columns,
                title_size=title_size,
                heading_size=heading_size,
                source="pdf",
            )
    except Exception:  # noqa: BLE001 - a broken PDF must not stop the pipeline
        return DEFAULT_TYPOGRAPHY
