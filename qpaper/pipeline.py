"""One call: paper in, revised PDF plus citation records and a change log out."""

from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from qcompare.compare import compare_document
from qcompare.library import load_library
from qcompare.models import Ledger
from qcompare.parse import load_document

from .html import write_citations_json, write_html
from .ieee import Issue, Severity, format_reference, has_errors, lint
from .pdf import build_pdf
from .rewrite import RewrittenPaper, change_to_row, rewrite_paper, summarise
from .style import DEFAULT_TYPOGRAPHY, Typography, detect_typography
from .synthesise import Synthesis, synthesise, to_latex, to_markdown


@dataclass(frozen=True)
class Artifacts:
    pdf: Path
    html: Path
    markdown: Path
    citations: Path
    changelog: Path
    lint: Path
    typography: Typography
    issues: tuple[Issue, ...]
    paper: RewrittenPaper
    ledger: Ledger
    dataset: object | None = None  # DatasetReport when the library came from a dataset

    @property
    def clean(self) -> bool:
        return not has_errors(list(self.issues))


def produce_paper(
    paper_path: str | Path,
    library_path: str | Path,
    out_dir: str | Path,
    engine: str = "auto",
) -> Artifacts:
    """Build the revised paper and every supporting artefact."""
    parsed = load_document(paper_path)
    library = load_library(library_path)
    ledger = compare_document(parsed, library, engine=engine)
    typography = detect_typography(paper_path)
    paper = rewrite_paper(parsed, ledger, library)

    issues = lint([c.source for c in paper.citations], list(paper.inline_order))

    folder = Path(out_dir)
    folder.mkdir(parents=True, exist_ok=True)
    pdf_path = build_pdf(paper, typography, folder / "paper.pdf")
    html_path = write_html(paper, typography, folder / "paper.html")
    citations_path = write_citations_json(paper, folder / "citations.json")
    markdown_path = _write_markdown(paper, folder / "paper.md")
    changelog_path = _write_changelog(paper, folder / "changelog.csv")
    lint_path = _write_lint(issues, folder / "lint.json")

    return Artifacts(
        pdf=pdf_path,
        html=html_path,
        markdown=markdown_path,
        citations=citations_path,
        changelog=changelog_path,
        lint=lint_path,
        typography=typography,
        issues=tuple(issues),
        paper=paper,
        ledger=ledger,
        dataset=getattr(library, "report", None),
    )


@dataclass(frozen=True)
class SynthesisArtifacts:
    pdf: Path
    html: Path
    markdown: Path
    latex: Path
    citations: Path
    manifest: Path
    synthesis: Synthesis
    issues: tuple[Issue, ...]
    dataset: object | None = None

    @property
    def clean(self) -> bool:
        return not has_errors(list(self.issues))


def produce_synthesis(
    library_path: str | Path,
    out_dir: str | Path,
    topic: str | None = None,
    engine: str = "auto",
) -> SynthesisArtifacts:
    """Write a full paper synthesised from the verified dataset."""
    library = load_library(library_path)
    synthesis = synthesise(library, topic=topic, engine=engine)
    issues = lint(
        [citation.source for citation in synthesis.paper.citations],
        list(synthesis.paper.inline_order),
    )
    typography = DEFAULT_TYPOGRAPHY
    folder = Path(out_dir)
    folder.mkdir(parents=True, exist_ok=True)

    pdf_path = build_pdf(
        synthesis.paper,
        typography,
        folder / "paper.pdf",
        edition="Synthesised edition",
        note="Synthesised from verified sources. Numbers mark citations; each source card opens the paper.",
    )
    html_path = write_html(
        synthesis.paper,
        typography,
        folder / "paper.html",
        subtitle="Synthesised paper",
    )
    citations_path = write_citations_json(synthesis.paper, folder / "citations.json")
    markdown_path = folder / "paper.md"
    markdown_path.write_text(to_markdown(synthesis), encoding="utf-8")
    latex_path = folder / "paper.tex"
    latex_path.write_text(to_latex(synthesis), encoding="utf-8")
    manifest_path = _write_manifest(synthesis, library, folder / "manifest.json", engine)

    return SynthesisArtifacts(
        pdf=pdf_path,
        html=html_path,
        markdown=markdown_path,
        latex=latex_path,
        citations=citations_path,
        manifest=manifest_path,
        synthesis=synthesis,
        issues=tuple(issues),
        dataset=getattr(library, "report", None),
    )


def _write_manifest(synthesis: Synthesis, library, path: Path, engine: str = "auto") -> Path:
    body = "\n\n".join(
        [synthesis.paper.title]
        + [section.title + "\n" + "\n".join(section.paragraphs) for section in synthesis.paper.sections]
    )
    payload = {
        "title": synthesis.paper.title,
        "words": synthesis.word_count,
        "sections": [
            {
                "title": section.title,
                "words": len(" ".join(section.paragraphs).split()),
                "paragraphs": len(section.paragraphs),
            }
            for section in synthesis.paper.sections
        ],
        "themes": list(synthesis.themes),
        "corpus": synthesis.corpus_size,
        "citations": len(synthesis.paper.citations),
        "sentencesChecked": synthesis.checks,
        "sentencesDropped": synthesis.dropped,
        "engine": engine,
        "synthetic": any(source.synthetic for source in library.sources()),
        "sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def synthesis_summary(artifacts: SynthesisArtifacts) -> list[str]:
    synthesis = artifacts.synthesis
    lines: list[str] = []
    if artifacts.dataset is not None:
        lines.append(
            f"Dataset: {artifacts.dataset.used} of {artifacts.dataset.rows} papers "
            f"from {artifacts.dataset.path}"
        )
    lines += [
        f"Words: {synthesis.word_count}",
        f"Sections: {len(synthesis.paper.sections)} · citations: {len(synthesis.paper.citations)}",
        f"Themes: {len(synthesis.themes)}",
        f"Sentences checked: {synthesis.checks} · dropped: {synthesis.dropped}",
        f"Lint: {sum(1 for i in artifacts.issues if i.severity is Severity.ERROR)} error(s), "
        f"{sum(1 for i in artifacts.issues if i.severity is Severity.WARNING)} warning(s)",
    ]
    return lines


def _write_markdown(paper: RewrittenPaper, path: Path) -> Path:
    lines = [f"# {paper.title}", ""]
    for section in paper.sections:
        lines.append(f"## {section.title}")
        lines.append("")
        for paragraph in section.paragraphs:
            lines.append(paragraph)
            lines.append("")
    if paper.citations:
        lines.append("## References")
        lines.append("")
        for citation in paper.citations:
            lines.append(f"[{citation.number}] {format_reference(citation.source)}")
            lines.append("")
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    return path


def _write_changelog(paper: RewrittenPaper, path: Path) -> Path:
    rows = [change_to_row(change) for change in paper.changes]
    fields = ["claim_id", "page", "action", "source_id", "note", "before", "after"]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    return path


def _write_lint(issues: list[Issue], path: Path) -> Path:
    errors = sum(1 for issue in issues if issue.severity is Severity.ERROR)
    warnings = sum(1 for issue in issues if issue.severity is Severity.WARNING)
    payload = {
        "errors": errors,
        "warnings": warnings,
        "issues": [
            {
                "code": issue.code,
                "message": issue.message,
                "severity": issue.severity.value,
                "sourceId": issue.source_id,
            }
            for issue in issues
        ],
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path


def summary_lines(artifacts: Artifacts) -> list[str]:
    paper = artifacts.paper
    changes = summarise(paper.changes)
    lines = []
    if artifacts.dataset is not None:
        lines.append(
            f"Dataset: {artifacts.dataset.used} of {artifacts.dataset.rows} papers "
            f"from {artifacts.dataset.path}"
        )
    else:
        lines.append(f"Library: {len(artifacts.ledger.anchors)} anchor source(s)")
    lines += [
        f"Engine: {artifacts.ledger.engine}",
        f"Typography: {artifacts.typography.describe()} (source: {artifacts.typography.source})",
        f"Sections: {len(paper.sections)} · citations: {len(paper.citations)}",
        "Edits: "
        + (", ".join(f"{key} {value}" for key, value in sorted(changes.items())) or "none"),
        f"Lint: {sum(1 for i in artifacts.issues if i.severity is Severity.ERROR)} error(s), "
        f"{sum(1 for i in artifacts.issues if i.severity is Severity.WARNING)} warning(s)",
    ]
    for warning in paper.warnings:
        lines.append(f"Warning: {warning}")
    return lines
