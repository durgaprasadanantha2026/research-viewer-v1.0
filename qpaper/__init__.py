"""qpaper — turn a paper and its claim ledger into a revised, cited PDF."""

from .citations import Citation, build_citations, link_target, page_url, resolve_url
from .ieee import Issue, Severity, format_reference, lint
from .pipeline import Artifacts, produce_paper
from .pdf import PdfError, build_pdf
from .rewrite import Change, RewrittenPaper, rewrite_paper
from .style import DEFAULT_TYPOGRAPHY, Typography, detect_typography

__all__ = [
    "Artifacts",
    "Change",
    "Citation",
    "DEFAULT_TYPOGRAPHY",
    "Issue",
    "PdfError",
    "RewrittenPaper",
    "Severity",
    "Typography",
    "build_citations",
    "build_pdf",
    "detect_typography",
    "format_reference",
    "lint",
    "link_target",
    "page_url",
    "produce_paper",
    "resolve_url",
    "rewrite_paper",
]
