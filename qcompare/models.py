"""Data model for literature-anchored claim comparison."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

SCHEMA_VERSION = 1
RULE_VERSION = "1.0.0"


class Verdict(str, Enum):
    SUPPORTED = "supported"
    PARTIALLY_SUPPORTED = "partially_supported"
    CONTRADICTED = "contradicted"
    UNVERIFIABLE = "unverifiable"
    NEEDS_SOURCE = "needs_source"


VERDICT_LABELS = {
    Verdict.SUPPORTED: "Supported",
    Verdict.PARTIALLY_SUPPORTED: "Partially supported",
    Verdict.CONTRADICTED: "Contradicted",
    Verdict.UNVERIFIABLE: "Unverifiable",
    Verdict.NEEDS_SOURCE: "Needs source",
}


class Severity(str, Enum):
    ERROR = "error"
    RISK = "risk"
    GAP = "gap"
    NONE = "none"


SEVERITY_LABELS = {
    Severity.ERROR: "Error",
    Severity.RISK: "Risk",
    Severity.GAP: "Gap",
    Severity.NONE: "OK",
}

SEVERITY_RANK = {
    Severity.ERROR: 0,
    Severity.RISK: 1,
    Severity.GAP: 2,
    Severity.NONE: 3,
}


class ClaimType(str, Enum):
    EQUATION = "equation"
    RESULT = "result"
    SCALING = "scaling"
    METHOD = "method"
    ASSUMPTION = "assumption"
    STATEMENT = "statement"


class Integrity(str, Enum):
    VERIFIED = "verified"
    MISUSED = "misused"
    NOT_FOUND = "not_found"
    UNCHECKED = "unchecked"
    NO_CITATION = "no_citation"


INTEGRITY_LABELS = {
    Integrity.VERIFIED: "Verified",
    Integrity.MISUSED: "Misused",
    Integrity.NOT_FOUND: "Not found",
    Integrity.UNCHECKED: "Unchecked",
    Integrity.NO_CITATION: "No citation",
}


class Tier(str, Enum):
    PEER_REVIEWED = "peer_reviewed"
    PREPRINT = "preprint"
    DOCUMENTATION = "documentation"
    BLOG = "blog"


TIER_RANK = {
    Tier.PEER_REVIEWED: 3,
    Tier.PREPRINT: 2,
    Tier.DOCUMENTATION: 1,
    Tier.BLOG: 0,
}


@dataclass(frozen=True)
class Source:
    """A paper in the verified library."""

    id: str
    title: str
    authors: tuple[str, ...] = ()
    year: int | None = None
    venue: str = ""
    doi: str | None = None
    tier: Tier = Tier.PREPRINT
    verified: bool = True
    synthetic: bool = False
    kind: str = ""  # journal | conference | preprint | book | web
    volume: str = ""
    issue: str = ""
    pages: str = ""
    month: str = ""
    publisher: str = ""
    url: str | None = None

    def short_cite(self) -> str:
        if self.authors:
            first = self.authors[0]
            surname = first.split()[-1] if first else first
            if len(self.authors) > 1:
                first = f"{surname} et al."
            else:
                first = surname
            year = f", {self.year}" if self.year else ""
            return f"{first}{year}"
        return self.id


@dataclass(frozen=True)
class SourceSentence:
    text: str
    section: str = ""
    page: int = 0


@dataclass(frozen=True)
class SourceDoc:
    source: Source
    sentences: tuple[SourceSentence, ...]


@dataclass(frozen=True)
class Reference:
    index: int
    raw: str
    title: str = ""
    authors: str = ""
    year: int | None = None
    doi: str | None = None
    source_id: str | None = None

    @property
    def resolved(self) -> bool:
        return self.source_id is not None


@dataclass(frozen=True)
class Section:
    title: str
    key: str
    page: int
    text: str
    paragraphs: tuple[str, ...] = ()


@dataclass(frozen=True)
class Claim:
    id: str
    text: str
    page: int
    section: str
    section_key: str
    type: ClaimType = ClaimType.STATEMENT
    ref_indices: tuple[int, ...] = ()
    numbers: tuple[tuple[float, str], ...] = ()

    @property
    def has_citation(self) -> bool:
        return bool(self.ref_indices)

    @property
    def is_key_section(self) -> bool:
        return self.section_key in {"abstract", "conclusion"}


@dataclass(frozen=True)
class Evidence:
    source_id: str
    source_title: str
    tier: Tier
    section: str
    page: int
    quote: str
    score: float
    relation: str  # "supports" or a conflict reason: "scaling", "direction", "number"
    reason: str = ""


@dataclass(frozen=True)
class Finding:
    claim: Claim
    verdict: Verdict
    severity: Severity
    integrity: Integrity
    confidence: float
    evidence: tuple[Evidence, ...] = ()
    cited_sources: tuple[str, ...] = ()
    conflict: bool = False
    reason: str = ""
    fix: str = ""
    entailment: float = 0.0
    contradiction: float = 0.0
    engine: str = "lexical"


@dataclass
class Ledger:
    paper_title: str
    paper_path: str
    paper_sha256: str
    anchors: tuple[Source, ...] = ()
    findings: tuple[Finding, ...] = ()
    references: tuple[Reference, ...] = ()
    warnings: list[str] = field(default_factory=list)
    rule_version: str = RULE_VERSION
    engine: str = "lexical"

    @property
    def report_id(self) -> str:
        payload = "|".join(
            [
                self.paper_sha256,
                ",".join(sorted(a.id for a in self.anchors)),
                ",".join(sorted(a.id for a in self.anchors if a.verified)),
                self.rule_version,
                self.engine,
            ]
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]

    def counts(self) -> dict[str, int]:
        out = {v.value: 0 for v in Verdict}
        for finding in self.findings:
            out[finding.verdict.value] += 1
        return out

    def severity_counts(self) -> dict[str, int]:
        out = {s.value: 0 for s in Severity}
        for finding in self.findings:
            out[finding.severity.value] += 1
        return out

    def integrity_counts(self) -> dict[str, int]:
        out = {i.value: 0 for i in Integrity}
        for finding in self.findings:
            out[finding.integrity.value] += 1
        return out

    def coverage(self) -> dict[str, Any]:
        total = len(self.findings)
        checked = sum(1 for f in self.findings if f.evidence)
        cited = sum(1 for f in self.findings if f.claim.has_citation)
        return {
            "claims": total,
            "claimsWithEvidence": checked,
            "claimsWithCitation": cited,
            "anchors": len(self.anchors),
            "references": len(self.references),
            "referencesResolved": sum(1 for r in self.references if r.resolved),
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA_VERSION,
            "ruleVersion": self.rule_version,
            "engine": self.engine,
            "reportId": self.report_id,
            "paper": {
                "title": self.paper_title,
                "path": self.paper_path,
                "sha256": self.paper_sha256,
            },
            "summary": {
                "verdicts": self.counts(),
                "severity": self.severity_counts(),
                "integrity": self.integrity_counts(),
            },
            "coverage": self.coverage(),
            "anchors": [
                {
                    "id": a.id,
                    "title": a.title,
                    "authors": list(a.authors),
                    "year": a.year,
                    "venue": a.venue,
                    "doi": a.doi,
                    "tier": a.tier.value,
                    "verified": a.verified,
                    "synthetic": a.synthetic,
                }
                for a in self.anchors
            ],
            "references": [
                {
                    "index": r.index,
                    "raw": r.raw,
                    "title": r.title,
                    "year": r.year,
                    "doi": r.doi,
                    "sourceId": r.source_id,
                    "resolved": r.resolved,
                }
                for r in self.references
            ],
            "warnings": list(self.warnings),
            "findings": [
                {
                    "claimId": f.claim.id,
                    "claim": f.claim.text,
                    "page": f.claim.page,
                    "section": f.claim.section,
                    "sectionKey": f.claim.section_key,
                    "type": f.claim.type.value,
                    "citations": list(f.claim.ref_indices),
                    "verdict": f.verdict.value,
                    "severity": f.severity.value,
                    "integrity": f.integrity.value,
                    "confidence": f.confidence,
                    "entailment": f.entailment,
                    "contradiction": f.contradiction,
                    "engine": f.engine,
                    "conflict": f.conflict,
                    "reason": f.reason,
                    "fix": f.fix,
                    "citedSources": list(f.cited_sources),
                    "evidence": [
                        {
                            "sourceId": e.source_id,
                            "sourceTitle": e.source_title,
                            "tier": e.tier.value,
                            "section": e.section,
                            "page": e.page,
                            "quote": e.quote,
                            "score": e.score,
                            "relation": e.relation,
                            "reason": e.reason,
                        }
                        for e in f.evidence
                    ],
                }
                for f in self.findings
            ],
        }


def claim_id(section_key: str, page: int, index: int, text: str) -> str:
    payload = f"{section_key}|{page}|{index}|{text.strip().lower()}"
    return "c-" + hashlib.sha1(payload.encode("utf-8")).hexdigest()[:10]
