# My Role — Literature-Anchored Comparison & Reproducible Report

Owner: me.
Scope:
1. Compare the user's own quantum research paper against verified literature.
2. Produce a review PDF in the user's own typography, with a citation after
   every finding.
3. Produce a **rewritten version of the user's paper**, built from the user's
   paper plus the earlier papers, with citations in **IEEE format**.

Status: design only. No code yet.

## North star

The user drops in their paper. They get back two documents: a marked-up review
that looks like their own paper, and a corrected draft with a clean IEEE
reference list, where every claim points to a real source.

## 1) Experiment comparisons → literature-anchored claim comparison

### The pipeline

1. **Ingest** the user's PDF. Parse title, abstract, sections, equations,
   references, figures and captions. Keep the page number of every block.
2. **Split into atomic claims.** One claim = one checkable statement. Types:
   definition, equation, method step, numerical result, scaling or complexity,
   hardware or noise assumption, interpretation, citation use.
3. **Build the anchor set.** Find the papers this claim must be checked
   against:
   - the user's own reference list, resolved to real papers;
   - library papers on the same topic;
   - fresh retrieval by claim (arXiv, Semantic Scholar or OpenAlex).
   Keep the top 3–5 per claim. **Show the anchor set to the user** — a fixed,
   visible list, not a hidden choice.
4. **Extract evidence.** For each claim, find the exact passage in the anchor
   paper that supports or contradicts it. Store the verbatim quote, the section
   and the page.
5. **Give a verdict.**
6. **Rank by severity** and build the review table.

### Verdicts (five only)

| Verdict | Meaning |
| --- | --- |
| `Supported` | A verified source states the same thing. |
| `Partially supported` | True under stated conditions, or true but incomplete. |
| `Contradicted` | A verified source states the opposite, or the number or scaling is wrong. |
| `Unverifiable` | No source found. Not an error, but not evidence either. |
| `Needs source` | The user states a fact with no citation at all. |

Also flag **`Conflicting sources`** when two verified papers disagree with each
other. Show both. Never pick one in silence.

### The agreement rule, made safe

The user's rule is: the literature wins. I keep that, with guards so it does not
become a false claim:

- **Default weight goes to literature**, and the tool never defends the user's
  paper for free.
- **Source tiers are visible.** Peer-reviewed > preprint > documentation >
  blog. A preprint alone cannot mark a claim `Contradicted`; it can mark it
  `Partially supported` or `Conflicting`.
- One source against the user is a `Conflict`. Two independent sources is
  `Contradicted`.

### Verdict engine: rules first, model second

1. **Rules layer**, cheap and explainable: number mismatch, wrong unit, scaling
   mismatch, a citation that does not exist, a citation that does not say what
   the user claims, a claim with no quote behind it.
2. **Model layer** only for meaning: does this quote support this claim?
3. If the two disagree, mark the claim `Unresolved` and show both reasons.

### Extra check: citation integrity

For every reference in the user's paper: does it exist, do author and year
match, does it say what the user claims, is it retracted? Result: `Verified`,
`Misused`, `Not found`.

### The review table (the Heptabase image)

Columns: `#`, `Claim`, `Where` (page and section), `Type`, `Verdict`,
`Severity`, `Evidence`, `Sources`, `How to fix`.

- Verdict and severity are colour pills, like `Verified` / `Needs source` in
  the inspiration image.
- Filters: verdict, severity, section. Sort: severity first.
- Group by paper section, so the author works section by section.
- Severity: `Error` (wrong equation, number or scaling, misused citation),
  `Risk` (unsupported or overclaimed), `Gap` (missing citation or limitation).
- Abstract and conclusion are checked first.

## 2) Reproducible reports → two documents from one claim ledger

Both outputs read the same claim ledger, so the review and the rewrite can never
disagree with each other.

### 2A. Review PDF in the user's typography

- Read font names, sizes, margins and column count from the PDF.
- Use the real font if it is available. Embedded fonts are often subsetted and
  unusable, so map to the closest metric-compatible font (Times → Liberation
  Serif, Arial → Liberation Sans, Computer Modern → Latin Modern).
- **State any substitution** in the footer. Never claim an exact match.
- Structure: cover and Report ID, summary counts, the review table, detailed
  findings (`Error` and `Risk` only, with the user's sentence, the source quote
  and page, the conflict, the fix), citation integrity table, sources,
  coverage and limits.

### 2B. The rewritten paper, IEEE format

The agent writes a corrected draft. It keeps what is right and fixes what is
wrong. It never invents.

**What changes, and only this:**

| Claim verdict | Edit |
| --- | --- |
| `Supported` | Keep. Add or keep the citation. |
| `Partially supported` | Add the condition ("under depolarising noise…"), keep the claim. |
| `Contradicted` | Replace with the source's statement, cite it, and note the change. |
| `Needs source` | Find a source. If none fits, mark it as the author's hypothesis. |
| `Unverifiable` | Keep, but label it as the author's own observation. |
| `Conflicting sources` | Present both, cite both, no side is chosen for the author. |

**What does not change:** the user's structure, figures, equations, data,
argument and voice. No new experiments. No new numbers. No new claims.

**Pipeline:**

1. Read the claim ledger and produce an edit plan (one action per claim).
2. Rewrite paragraph by paragraph, so the text still reads like one paper.
3. Insert in-text citations, numbering them in order of first appearance.
4. Build the reference list from real metadata only (Crossref, DOI, arXiv).
5. Lint the IEEE style (below).
6. Run a plagiarism guard: no 8-word overlap with an anchor unless it is a
   quoted passage.
7. Export: `paper.pdf`, `paper.docx` or `.tex`, `refs.bib`, `changelog.csv`.

**Typography:** start from the official IEEE conference template. Do not
rebuild it by hand. The template decides columns, margins and type sizes.

### IEEE citation rules to follow (checked against the IEEE Reference Guide)

In-text:

- Numbers on the text line, in square brackets, inside the punctuation:
  "as shown by Brown [4], [5]."
- Start at [1] and number by **order of first appearance**.
- Ranges and lists: `[2], [4]–[7], [9]`.
- A repeated source keeps its old number. Never make a second number.
- In text, use *et al.* when three or more names: `Wood et al. [7]`.
- One number, one reference. Never combine two sources under one number.

Reference list:

- Numbers flush left in their own column, hanging indent.
- Author: initials, then surname. List up to six names. More than six: first
  author, then *et al.*
- Every reference ends with a period, except one that ends with a URL.
- DOI goes at the end as `doi: 10.xxxx/yyyy.`
- Cite the published version when one exists, not the preprint.

Templates, copy exactly:

```
[1] J. K. Author, "Name of paper," Abbrev. Title of Periodical, vol. x,
    no. x, pp. xxx–xxx, Abbrev. Month year, doi: xxx.

[2] J. K. Author, "Title of paper," in Abbrev. Name of Conf., year,
    pp. xxx–xxx, doi: xxx.

[3] J. K. Author, Title of Book. City, State, Country: Publisher, year.

[4] J. K. Author, "Title of chapter," in Title of Published Book,
    X. Editor, Ed., City, State, Country: Publisher, year, pp. xxx–xxx.

[5] J. K. Author, "Title of paper," year, arXiv:xxxx.xxxxx.

[6] J. K. Author. "Page Title." Website Title. Accessed: Month Day, Year.
    [Online]. Available: https://url

[7] J. K. Author. Title of Software. (version). Publisher. Accessed:
    Month Day, Year. [Online]. Available: https://url
```

Journal and book titles are italic. Months are abbreviated: Jan., Feb., Mar.,
Apr., May, Jun., Jul., Aug., Sep., Oct., Nov., Dec. Page ranges use an en dash.

### "No mistakes" guard — a script, not a promise

Write `refs_lint.py`. Export must fail if any check fails:

- [ ] Every `[n]` in the text has exactly one reference, and the reverse.
- [ ] Numbers ascend by first appearance, with no gaps.
- [ ] Every reference resolves to a real record (DOI, Crossref or arXiv ID).
      **Zero model-written references.**
- [ ] Title, authors, venue, year and pages match the record field by field.
- [ ] Author count and initials follow the six-name rule.
- [ ] Journal abbreviation and italics present.
- [ ] `doi:` present and last; final period present.
- [ ] Accessed date only on web sources.
- [ ] No mixed styles (no author–year text, no footnotes).
- [ ] Every quote is a verbatim string match in the fetched source text.
- [ ] No 8-word overlap with an anchor outside quotes.
- [ ] `changelog.csv` has one row for every edit, with claim ID and source.

If a check fails, the report says so. It never ships a broken reference list.

## What "reproducible" means here

- Same paper + same anchor set + same model and rule versions → same findings.
- `manifest.json` stores the `sha256` of the input PDF, the anchor IDs and
  versions, the prompt, model and rule-set versions, and the timestamp.
- Every document shows a **Report ID** (hash). Re-running the same manifest must
  give the same verdicts. If it does not, say so.
- Export a zip: `report.pdf`, `report.md`, `paper.pdf`, `refs.bib`,
  `changelog.csv`, `claims.json`, `sources.json`, `manifest.json`.

## Labels for honesty

Every statement carries one tag: `literature`, `simulation`, `agent`. Anything
the model inferred without a quote stays `agent` and is marked as not verified.

## Build pieces I need

| Piece | Note |
| --- | --- |
| PDF parser with page anchors | PyMuPDF or `pdfplumber`; keep page and block ids |
| Paper search | arXiv API first; Semantic Scholar or OpenAlex for metadata and DOI |
| Metadata resolver | Crossref for every reference; never trust model output |
| PDF writer | HTML + CSS printed by headless Chromium for the review; IEEE template for the paper |
| Claim store | one JSON record per claim; every output reads it |
| Rules layer | numeric and citation checks, no model needed |
| `refs_lint.py` | IEEE style checker, exits non-zero on failure |

## Dependencies on the team

| Need | From | Fallback |
| --- | --- | --- |
| Paper library and search | research owner | arXiv API directly |
| Model router (2 open + 2 closed) | orchestration owner | one model, marked in the manifest |
| Simulation runs | simulation owner | drop the simulation section |
| Anchored PDF viewer | front end | page number only |

## Demo script (90 seconds, my part)

1. Upload a real quantum preprint.
2. Show the anchor set: four verified papers, with links.
3. Review table: one `Contradicted` scaling claim, one `Misused` citation.
4. Export the review PDF: the paper's own font and size, a citation on every
   finding, Report ID.
5. Switch to the **rewritten paper**: the bad claim is corrected, the citation
   list is IEEE, the linter passes.
6. Press **Re-run review**: same Report ID, same verdicts.

## Acceptance checklist

- [ ] Upload a PDF, get claims with page numbers.
- [ ] Anchor set is visible and clickable.
- [ ] Every verdict has a verbatim quote and a source.
- [ ] `Contradicted` needs a second source, or shows as `Conflict`.
- [ ] Review PDF uses the paper's font, size and margins, and states any
      substitution.
- [ ] Rewritten paper keeps the user's structure and voice.
- [ ] Reference list passes `refs_lint.py` with zero warnings.
- [ ] In-text numbers match the reference list exactly.
- [ ] Every edit appears in `changelog.csv` with its source.
- [ ] Report ID is stable on re-run.

## Risks

- **Overclaiming agreement.** Fix: source tiers, second source, `Conflict`.
- **Hallucinated references.** Fix: Crossref or arXiv lookup only; lint gate.
- **Hallucinated quotes.** Fix: string match in fetched text.
- **The rewrite drifts from the user's paper.** Fix: paragraph-level edits,
  change log, and never add data.
- **Plagiarism from anchors.** Fix: overlap check plus paraphrase.
- **Font matching fails.** Fix: metric-compatible fallback plus footer note.
- **Scope.** No plagiarism report, no journal submission, no new experiments.
