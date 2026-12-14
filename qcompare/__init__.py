"""qcompare — literature-anchored comparison of a paper's claims."""

from .compare import compare, compare_document
from .dataset import DatasetError, DatasetReport, load_dataset
from .library import Library, LibraryError, load_library
from .models import (
    Claim,
    Evidence,
    Finding,
    Integrity,
    Ledger,
    Severity,
    Source,
    Tier,
    Verdict,
)
from .parse import ParseError, ParsedPaper, load_document, parse_text
from .render import to_html, to_markdown, write_outputs
from .semantic import (
    SemanticEngine,
    SemanticHit,
    SemanticUnavailable,
    decide_semantic,
    get_engine,
    reset_engine,
)

__all__ = [
    "compare",
    "compare_document",
    "DatasetError",
    "DatasetReport",
    "load_dataset",
    "Library",
    "LibraryError",
    "load_library",
    "load_document",
    "parse_text",
    "ParsedPaper",
    "ParseError",
    "Claim",
    "Evidence",
    "Finding",
    "Integrity",
    "Ledger",
    "Severity",
    "Source",
    "Tier",
    "Verdict",
    "to_html",
    "to_markdown",
    "write_outputs",
    "SemanticEngine",
    "SemanticHit",
    "SemanticUnavailable",
    "decide_semantic",
    "get_engine",
    "reset_engine",
]
