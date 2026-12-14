"""Command line interface: python -m qcompare compare PAPER --library DIR"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .compare import compare_document
from .library import LibraryError, load_library
from .parse import ParseError, load_document
from .render import write_outputs


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="qcompare",
        description="Compare the claims in a paper against a verified source library.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("compare", help="compare one paper against a library")
    run.add_argument("paper", help="path to the paper (.pdf, .txt or .md)")
    run.add_argument(
        "--library",
        required=True,
        help="folder of source .json files, or a research-paper dataset (.csv, .json, .jsonl, .parquet)",
    )
    run.add_argument("--out", default="out", help="output folder (default: out)")
    run.add_argument("--top-k", type=int, default=5, help="max passages per claim (default: 5)")
    run.add_argument(
        "--engine",
        choices=("auto", "semantic", "lexical"),
        default="auto",
        help="auto: semantic when the model loads, else word matching (default: auto)",
    )
    run.add_argument("--print-json", action="store_true", help="print the ledger JSON to stdout")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "compare":
        return _compare(args)
    parser.print_help()
    return 2


def _compare(args: argparse.Namespace) -> int:
    try:
        paper = load_document(args.paper)
        library = load_library(args.library)
        ledger = compare_document(paper, library, top_k=args.top_k, engine=args.engine)
    except (ParseError, LibraryError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    written = write_outputs(ledger, args.out)
    report = getattr(library, "report", None)
    if report is not None:
        print(
            f"Dataset: {report.used} of {report.rows} papers from {report.path}"
            + (f" ({report.skipped} rows skipped)" if report.skipped else "")
        )
    else:
        print(f"Library: {len(library.sources())} source file(s)")
    print(f"Paper: {ledger.paper_title}")
    print(f"Engine: {ledger.engine}")
    print(f"Report ID: {ledger.report_id}")
    counts = ledger.counts()
    print(
        "Verdicts: "
        + ", ".join(
            [
                f"supported {counts['supported']}",
                f"partially supported {counts['partially_supported']}",
                f"contradicted {counts['contradicted']}",
                f"unverifiable {counts['unverifiable']}",
                f"needs source {counts['needs_source']}",
            ]
        )
    )
    print("Anchors: " + ", ".join(a.id for a in ledger.anchors))
    for path in written:
        print(f"wrote {Path(path)}")
    if args.print_json:
        print(json.dumps(ledger.to_dict(), indent=2, ensure_ascii=False))
    return 0
