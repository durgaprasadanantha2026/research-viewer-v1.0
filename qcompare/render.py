"""Render a ledger as markdown and HTML, and write the output files."""

from __future__ import annotations

import html
import json
from pathlib import Path

from .models import (
    INTEGRITY_LABELS,
    SEVERITY_LABELS,
    VERDICT_LABELS,
    Finding,
    Ledger,
    Severity,
    Verdict,
)

PILL_COLORS = {
    Verdict.SUPPORTED: ("#e7f6ec", "#1a7f37"),
    Verdict.PARTIALLY_SUPPORTED: ("#fff4d6", "#8a6100"),
    Verdict.CONTRADICTED: ("#fde8e8", "#b42318"),
    Verdict.UNVERIFIABLE: ("#eef0f3", "#475467"),
    Verdict.NEEDS_SOURCE: ("#f2ecfb", "#5b2ea6"),
}


def _clean(text: str, limit: int | None = None) -> str:
    flat = " ".join(text.split())
    if limit and len(flat) > limit:
        flat = flat[: limit - 1].rstrip() + "…"
    return flat


def _md_escape(text: str, limit: int | None = None) -> str:
    return _clean(text, limit).replace("|", "\\|")


def _quote(finding: Finding, limit: int = 140) -> str:
    if not finding.evidence:
        return "—"
    best = finding.evidence[0]
    return f'"{_md_escape(best.quote)}" [{best.source_id}]'[: limit + 20]


def _summary_lines(ledger: Ledger) -> list[str]:
    counts = ledger.counts()
    severity = ledger.severity_counts()
    total = len(ledger.findings) or 1
    agreement = round(100.0 * counts[Verdict.SUPPORTED.value] / total)
    lines = [
        f"Claims checked: {len(ledger.findings)}",
        f"Supported: {counts['supported']}  |  Partially supported: {counts['partially_supported']}  |  "
        f"Contradicted: {counts['contradicted']}",
        f"Unverifiable: {counts['unverifiable']}  |  Needs source: {counts['needs_source']}",
        f"Severity: {severity['error']} error(s), {severity['risk']} risk(s), {severity['gap']} gap(s)",
        f"Supported share: {agreement}%",
        f"Engine: {ledger.engine}"
        + (" (entailment threshold 0.70, margin 0.15)" if ledger.engine == "semantic" else " (word overlap)"),
    ]
    return lines


def to_markdown(ledger: Ledger) -> str:
    counts = ledger.counts()
    coverage = ledger.coverage()
    lines: list[str] = []
    lines.append(f"# Comparison report — {_clean(ledger.paper_title, 120)}")
    lines.append("")
    lines.append(
        f"Report ID: `{ledger.report_id}`  |  Rule version: {ledger.rule_version}  |  "
        f"Engine: {ledger.engine}"
    )
    lines.append("")
    lines.append(f"Paper: `{ledger.paper_path}`")
    lines.append("")
    lines.append("## Summary")
    lines.append("")
    for line in _summary_lines(ledger):
        lines.append(f"- {line}")
    lines.append("")
    lines.append("## Anchor set")
    lines.append("")
    if ledger.anchors:
        for anchor in ledger.anchors:
            tier = anchor.tier.value.replace("_", " ")
            lines.append(
                f"- `{anchor.id}` — {_clean(anchor.title, 140)} ({anchor.short_cite()}, {tier})"
            )
    else:
        lines.append("- No anchor source matched this paper.")
    lines.append("")
    lines.append("## Findings")
    lines.append("")
    lines.append(
        "| # | Claim | Where | Type | Verdict | Severity | Evidence | Sources | How to fix |"
    )
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for number, finding in enumerate(ledger.findings, start=1):
        claim = finding.claim
        verdict = VERDICT_LABELS[finding.verdict]
        severity = SEVERITY_LABELS[finding.severity]
        sources = ", ".join(finding.cited_sources) or "—"
        lines.append(
            "| {n} | {claim} | p.{page} · {section} | {type} | {verdict} | {severity} | {evidence} | {sources} | {fix} |".format(
                n=number,
                claim=_md_escape(claim.text, 180),
                page=claim.page,
                section=_md_escape(claim.section, 40),
                type=claim.type.value,
                verdict=verdict,
                severity=severity,
                evidence=_quote(finding),
                sources=_md_escape(sources),
                fix=_md_escape(finding.fix, 180),
            )
        )
    lines.append("")
    lines.append("## Coverage and limits")
    lines.append("")
    lines.append(
        f"- Claims: {coverage['claims']} | with evidence: {coverage['claimsWithEvidence']} | "
        f"with citation: {coverage['claimsWithCitation']}"
    )
    lines.append(
        f"- References: {coverage['references']} | resolved to a library source: {coverage['referencesResolved']}"
    )
    lines.append("- This review checks statements against the library only. Absence of a source is not proof of an error.")
    if ledger.warnings:
        lines.append("")
        lines.append("### Warnings")
        lines.append("")
        for warning in ledger.warnings:
            lines.append(f"- {warning}")
    lines.append("")
    return "\n".join(lines)


def to_html(ledger: Ledger) -> str:
    counts = ledger.counts()
    rows: list[str] = []
    for number, finding in enumerate(ledger.findings, start=1):
        background, ink = PILL_COLORS[finding.verdict]
        best = finding.evidence[0] if finding.evidence else None
        quote = html.escape(_clean(best.quote, 220)) if best else "—"
        source = html.escape(best.source_id) if best else ""
        rows.append(
            "<tr>"
            f'<td class="num">{number}</td>'
            f'<td class="claim">{html.escape(finding.claim.text)}</td>'
            f'<td class="where">p.{finding.claim.page} · {html.escape(finding.claim.section)}</td>'
            f"<td>{finding.claim.type.value}</td>"
            f'<td><span class="pill" style="background:{background};color:{ink}">{VERDICT_LABELS[finding.verdict]}</span></td>'
            f"<td>{SEVERITY_LABELS[finding.severity]}</td>"
            f'<td class="evidence">{quote} <span class="src">{source}</span></td>'
            f"<td>{html.escape(finding.fix)}</td>"
            "</tr>"
        )
    anchors = "".join(
        f"<li><code>{html.escape(a.id)}</code> — {html.escape(a.title)} ({html.escape(a.short_cite())}, {a.tier.value})</li>"
        for a in ledger.anchors
    )
    warnings = "".join(f"<li>{html.escape(w)}</li>" for w in ledger.warnings)
    summary = "".join(f"<li>{html.escape(line)}</li>" for line in _summary_lines(ledger))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Comparison report — {html.escape(ledger.paper_title)}</title>
<style>
  :root {{ font-family: -apple-system, "Segoe UI", Roboto, sans-serif; }}
  body {{ margin: 0; padding: 32px; background: #faf9f7; color: #1f1f1f; }}
  h1 {{ font-size: 22px; margin: 0 0 4px; }}
  .meta {{ color: #6b6b6b; font-size: 13px; margin-bottom: 24px; }}
  .card {{ background: #fff; border: 1px solid #e6e3de; border-radius: 12px; padding: 18px 20px; margin-bottom: 20px; }}
  ul {{ margin: 6px 0 0 18px; padding: 0; font-size: 13px; line-height: 1.6; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; background: #fff; }}
  th {{ text-align: left; font-weight: 600; color: #6b6b6b; border-bottom: 1px solid #e6e3de; padding: 10px 8px; }}
  td {{ border-bottom: 1px solid #f0eeea; padding: 10px 8px; vertical-align: top; }}
  td.claim {{ max-width: 320px; }}
  td.evidence {{ max-width: 280px; color: #3d3d3d; }}
  .src {{ color: #8a8a8a; font-size: 12px; }}
  .pill {{ display: inline-block; padding: 2px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; }}
  .num {{ color: #9a9a9a; }}
</style>
</head>
<body>
<h1>Comparison report — {html.escape(ledger.paper_title)}</h1>
<div class="meta">Report ID {ledger.report_id} · rule version {ledger.rule_version} · anchors {len(ledger.anchors)} ·
supported {counts['supported']} / contradicted {counts['contradicted']} / needs source {counts['needs_source']}</div>
<div class="card"><strong>Summary</strong><ul>{summary}</ul></div>
<div class="card"><strong>Anchor set</strong><ul>{anchors or '<li>No anchor source matched.</li>'}</ul></div>
<table>
<thead><tr><th>#</th><th>Claim</th><th>Where</th><th>Type</th><th>Verdict</th><th>Severity</th><th>Evidence</th><th>How to fix</th></tr></thead>
<tbody>{''.join(rows)}</tbody>
</table>
<div class="card" style="margin-top:20px"><strong>Warnings</strong><ul>{warnings or '<li>None.</li>'}</ul></div>
</body>
</html>
"""


def write_outputs(ledger: Ledger, out_dir: str | Path) -> list[Path]:
    folder = Path(out_dir)
    folder.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    json_path = folder / "claims.json"
    json_path.write_text(json.dumps(ledger.to_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    written.append(json_path)
    md_path = folder / "review.md"
    md_path.write_text(to_markdown(ledger), encoding="utf-8")
    written.append(md_path)
    html_path = folder / "review.html"
    html_path.write_text(to_html(ledger), encoding="utf-8")
    written.append(html_path)
    summary_path = folder / "summary.txt"
    summary_path.write_text("\n".join(_summary_lines(ledger)) + f"\nReport ID: {ledger.report_id}\n", encoding="utf-8")
    written.append(summary_path)
    return written


__all__ = ["to_markdown", "to_html", "write_outputs", "SEVERITY_LABELS", "INTEGRITY_LABELS"]
