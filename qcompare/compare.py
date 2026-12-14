"""Run the full comparison: parse, retrieve, verify, decide."""

from __future__ import annotations

from pathlib import Path

from .anchors import LibraryIndex, select_anchors
from .evidence import gather_evidence
from .library import Library, load_library, resolve_references
from .models import SEVERITY_RANK, Ledger
from .parse import ParsedPaper, load_document
from .semantic import SemanticEngine, SemanticUnavailable, decide_semantic, get_engine
from .text import content_tokens
from .verdicts import decide

ENGINES = ("auto", "semantic", "lexical")


def compare_document(
    paper: ParsedPaper,
    library: Library,
    top_k: int = 5,
    engine: str = "auto",
    semantic_engine: SemanticEngine | None = None,
) -> Ledger:
    """Compare one parsed paper against one library.

    engine="semantic" uses embeddings plus NLI. engine="lexical" uses word
    overlap. engine="auto" tries semantic first and says so when it falls back.
    """
    if top_k < 1:
        raise ValueError("top_k must be at least 1")
    if engine not in ENGINES:
        raise ValueError(f"engine must be one of {', '.join(ENGINES)}")

    references = resolve_references(paper.references, library)
    resolved = {ref.index: ref.source_id for ref in references}
    known = {ref.index for ref in references}
    by_index = {ref.index: ref for ref in references}
    warnings: list[str] = []

    mode = engine
    semantic: SemanticEngine | None = None
    if engine in {"auto", "semantic"}:
        try:
            semantic = semantic_engine or get_engine()
            mode = "semantic"
        except SemanticUnavailable as exc:
            if engine == "semantic":
                raise
            mode = "lexical"
            warnings.append(f"Semantic model unavailable ({exc}). Used word matching.")

    findings = []
    used: set[str] = set()

    if mode == "semantic" and semantic is not None:
        for claim in paper.claims:
            hits = semantic.verify(claim.text, library, top_k=top_k)
            findings.append(decide_semantic(claim, hits, resolved, known, by_index))
            used.update(hit.source_id for hit in hits)
    else:
        index = LibraryIndex(library)
        for claim in paper.claims:
            tokens = content_tokens(claim.text)
            cited = tuple(sorted({resolved[i] for i in claim.ref_indices if resolved.get(i)}))
            anchor_ids = select_anchors(tokens, index, cited_source_ids=cited, top_k=top_k)
            evidence = gather_evidence(claim.text, anchor_ids, index)
            findings.append(decide(claim, evidence, resolved, known, by_index))
            used.update(anchor_ids)

    findings.sort(
        key=lambda f: (
            SEVERITY_RANK[f.severity],
            0 if f.claim.is_key_section else 1,
            f.claim.page,
            f.claim.id,
        )
    )
    anchors = tuple(
        sorted((library.by_id(sid).source for sid in used if library.by_id(sid)), key=lambda s: s.id)
    )

    synthetic = [a.id for a in anchors if a.synthetic]
    if synthetic:
        warnings.append("Library contains synthetic demo sources: " + ", ".join(sorted(synthetic)))
    unresolved = [ref.index for ref in references if not ref.resolved]
    if unresolved:
        warnings.append(
            "References not matched to a library source: " + ", ".join(f"[{i}]" for i in sorted(unresolved))
        )
    unexamined = sum(1 for f in findings if not f.evidence)
    if unexamined:
        warnings.append(f"{unexamined} claim(s) had no matching source sentence")

    return Ledger(
        paper_title=paper.title,
        paper_path=paper.path,
        paper_sha256=paper.sha256,
        anchors=anchors,
        findings=tuple(findings),
        references=references,
        warnings=warnings,
        engine=mode,
    )


def compare(
    paper_path: str | Path,
    library_path: str | Path,
    top_k: int = 5,
    engine: str = "auto",
) -> Ledger:
    """Compare a paper file against a library folder or dataset file."""
    paper = load_document(paper_path)
    library = load_library(library_path)
    return compare_document(paper, library, top_k=top_k, engine=engine)
