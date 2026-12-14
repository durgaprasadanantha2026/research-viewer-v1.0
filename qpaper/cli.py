"""Command line: python -m qpaper build PAPER --library DIR --out DIR"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from qcompare.library import LibraryError
from qcompare.parse import ParseError

from .ieee import Severity
from .pdf import PdfError
from .pipeline import produce_paper, produce_synthesis, summary_lines, synthesis_summary


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="qpaper",
        description="Write a revised paper with verified, linked IEEE citations.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("build", help="build the revised PDF from a paper")
    run.add_argument("paper", help="path to the source paper (.pdf, .txt or .md)")
    run.add_argument(
        "--library",
        required=True,
        help="folder of source .json files, or a research-paper dataset (.csv, .json, .jsonl, .parquet)",
    )
    run.add_argument("--out", default="out/paper", help="output folder (default: out/paper)")
    run.add_argument(
        "--engine",
        choices=("auto", "semantic", "lexical"),
        default="auto",
        help="auto: semantic when the model loads, else word matching (default: auto)",
    )
    syn = sub.add_parser(
        "synthesise",
        help="write a full paper from verified dataset passages",
    )
    syn.add_argument(
        "--library",
        required=True,
        help="research-paper dataset (.csv, .json, .jsonl, .parquet)",
    )
    syn.add_argument("--topic", help="topic of the paper (default: read from the dataset)")
    syn.add_argument("--out", default="out/synthesis", help="output folder (default: out/synthesis)")
    syn.add_argument(
        "--engine",
        choices=("auto", "semantic", "lexical"),
        default="auto",
        help="auto: semantic when the model loads, else word matching (default: auto)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "synthesise":
        try:
            synthesis = produce_synthesis(
                args.library, args.out, topic=args.topic, engine=args.engine
            )
        except (LibraryError, PdfError, ValueError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        for line in synthesis_summary(synthesis):
            print(line)
        for path in (
            synthesis.pdf,
            synthesis.html,
            synthesis.markdown,
            synthesis.latex,
            synthesis.citations,
            synthesis.manifest,
        ):
            print(f"wrote {Path(path)}")
        for issue in synthesis.issues:
            if issue.severity is Severity.ERROR:
                print(f"lint error: {issue.message}")
        return 0 if synthesis.clean else 3
    if args.command != "build":
        parser.print_help()
        return 2
    try:
        artifacts = produce_paper(args.paper, args.library, args.out, engine=args.engine)
    except (ParseError, LibraryError, PdfError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    for line in summary_lines(artifacts):
        print(line)
    for issue in artifacts.issues:
        if issue.severity is Severity.ERROR:
            print(f"lint error: {issue.message}")
    for path in (
        artifacts.pdf,
        artifacts.html,
        artifacts.markdown,
        artifacts.citations,
        artifacts.changelog,
        artifacts.lint,
    ):
        print(f"wrote {Path(path)}")

    if artifacts.issues:
        for issue in artifacts.issues:
            if issue.severity is Severity.WARNING:
                print(f"lint warning: {issue.message}")
    return 0 if artifacts.clean else 3
