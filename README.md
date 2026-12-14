# Quantum Research Copilot — comparison and revised paper

Part of the Quantum Research Copilot, track 08. Two parts:

- **`qcompare`** — role 1: check the claims in the user's paper against a
  library of verified papers.
- **`qpaper`** — role 2: write the revised paper as a PDF in the user's own
  typography, with linked IEEE citations.

No model decides a verdict or writes a reference. The rules run on the text, so
every finding can be checked by hand and gives the same result twice.

## Quick start

```bash
python -m pip install -r requirements.txt
python -m qcompare compare fixtures/demo_paper.txt --library fixtures/demo_library --out out/demo
```

Output:

- `claims.json` — the full ledger, with evidence and report ID
- `review.md` — the review table
- `review.html` — the same table with verdict pills
- `summary.txt` — counts only

Paper formats: `.pdf` (text PDFs), `.txt`, `.md`.

## How it works

1. **Parse** the paper into pages, sections, claims and references.
   Page numbers are kept for every claim.
2. **Anchor** each claim to 1–5 library papers, using an IDF-weighted word
   overlap score. The anchor set is written into the output.
3. **Find evidence**: the best sentence in each anchor paper, kept as a
   verbatim quote with its section and page.
4. **Decide** with rules:
   - same scaling word → support
   - different scaling word, opposite direction, or a different number with the
     same unit and context → conflict
   - a conflict with a peer-reviewed source, or with two sources → `contradicted`
   - a conflict with a preprint only → `partially supported`
5. **Check citations**: does the reference exist, and does the cited paper say
   this? Result: `verified`, `misused`, `not found` or `unchecked`.

## Verdicts

| Verdict | Meaning |
| --- | --- |
| `supported` | A source states the same thing. |
| `partially_supported` | True with a condition, loosely worded, or only a preprint agrees. |
| `contradicted` | A peer-reviewed source says otherwise. |
| `unverifiable` | No source found, but the claim carries a citation. |
| `needs_source` | No citation and no matching source. |

Severity: `error` for a contradiction, a misused citation or a missing
reference number; `risk` for partial support; `gap` for a missing source.

## Library format

One JSON file per source in a folder:

```json
{
  "source": {
    "id": "src-trainability",
    "title": "Trainability of variational quantum circuits",
    "authors": ["A. Demo", "B. Sample"],
    "year": 2023,
    "venue": "Demo Journal of Quantum Information",
    "doi": "10.5555/demo.2023.001",
    "tier": "peer_reviewed",
    "verified": true,
    "synthetic": true
  },
  "sentences": [
    {
      "section": "3 Results",
      "page": 4,
      "text": "Barren plateaus are regions where the variance of parameter gradients decays exponentially with circuit depth."
    }
  ]
}
```

`tier` is one of `peer_reviewed`, `preprint`, `documentation`, `blog`.
A preprint alone cannot make a claim `contradicted`.

## Role 2 — the revised paper

```bash
python -m qpaper build fixtures/demo_paper_styled.pdf --library fixtures/demo_library --out out/paper
```

Output:

- `paper.pdf` — the revised paper, in the source paper's font, size, leading,
  margins and page size
- `paper.html` — the same paper with Google-style citation chips: hover a chip
  to see the source card, click it to open the paper at the cited page
- `paper.md` — plain text with the IEEE reference list
- `citations.json` — number, title, authors, DOI, URL, page link, colour, IEEE
  string. The web UI reads this to draw its own cards
- `changelog.csv` — every edit: what changed, why, and from which source
- `lint.json` — the IEEE check result

### What it changes

Only claims the ledger marks as wrong:

| Verdict | Edit |
| --- | --- |
| `contradicted` | the sentence is replaced with the source's statement and its citation |
| `misused` | the wrong citation is swapped for the source that does state it |
| `not found` | the broken citation number is removed |
| everything else | kept as written |

Nothing is invented: no new data, no new claims, no new references.

### Typography match

The tool reads the source PDF and copies:

- font family, body size and line spacing
- page size and margins
- column count (one or two)
- title and heading sizes

If the exact font file is not on the machine, it uses the closest built-in font
and says so in the footer. A `.txt` paper has no typography, so a clean default
is used.

### Citations

- Inline markers are `[1]`, `[2]` in IEEE order of first appearance, each in a
  light chip of its source colour.
- Each chip is a link. arXiv links open the exact page
  (`https://arxiv.org/pdf/2401.00002#page=2`). DOI links open the paper's
  landing page, because a DOI cannot point at a page.
- The reference list is a card per source: a colour square, the IEEE reference,
  the domain, the cited page, and an `open paper` link.
- `refs_lint` blocks the export on a real error: wrong numbering, a missing
  title or author, a malformed author name, a duplicate, or a reference that
  cannot be opened.

## Full paper synthesis

`qpaper synthesise` writes a complete paper from the dataset, not a revision of
your own paper:

```bash
python -m qpaper synthesise --library data/quantum_papers.csv --out out/synthesis
python -m qpaper synthesise --library data/quantum_papers.csv --topic "barren plateaus"
```

Output: `paper.md` (LaTeX math, IEEE references), `paper.tex`, `paper.pdf`,
`paper.html`, `citations.json`, `manifest.json`.

Structure: Abstract, Introduction, Related Work, Theoretical Framework,
Methodology, Discussion, Conclusion, References. Each section has a word budget
(`BUDGETS` in `qpaper/synthesise.py`); the paper lands at about 2,900 words and
5 pages.

Grounding: a factual sentence enters the draft only as a verbatim quote from a
dataset abstract, with the source cited. Corpus statistics are computed from the
dataset. The formal section is derivations only: definitions, two assumptions,
Theorem 1, a four-step proof, and Corollary 1. The verifier checks every sentence
before export; a failing sentence is dropped and counted in `manifest.json`.

## How a claim is verified

Two models run, in this order:

1. **Retrieval.** An embedding model (`all-MiniLM-L6-v2`) scores every source
   sentence against the claim and keeps the closest four.
2. **Entailment.** An NLI cross-encoder (`nli-MiniLM2-L6-H768`) reads each
   passage with the claim and returns three probabilities: entailment,
   contradiction, neutral.

A claim is `supported` only when all of these hold:

- entailment is at least **0.70**, and
- entailment beats neutral by at least **0.15**, and
- no rule guard fires: no number clash, no scaling clash (linear vs
  exponential), no direction clash (grows vs decays), no absolute word the
  source does not use (`all`, `every`, `always`, `never`, `proves`), and no
  number in the claim that the source does not contain.

A claim is `contradicted` when the NLI model gives contradiction at least
**0.70** (and more than entailment), or when a rule guard fires. A conflict
from a preprint alone stays `unverifiable`.

Everything else is `unverifiable` (or `needs_source` when the claim has no
citation). The report shows the entailment score, so a borderline case is
visible.

```bash
python -m qcompare compare paper.pdf --library data/quantum_papers.csv --engine semantic
python -m qcompare compare paper.pdf --library data/quantum_papers.csv --engine lexical
```

`--engine auto` is the default. It uses the semantic path when the model loads.
If the model cannot load, it falls back to word matching and adds a warning to
the report. `--engine semantic` never falls back; it stops with an error.

Models download on first use (about 180 MB). Change them with
`QCOMPARE_EMBED_MODEL` and `QCOMPARE_NLI_MODEL`.

## Real dataset (Kaggle)

Pass a dataset file instead of a folder:

```bash
python -m qcompare compare paper.pdf --library data/quantum_papers.csv --out out/real
python -m qpaper build paper.pdf --library data/quantum_papers.csv --out out/real_paper
```

Formats: `.csv`, `.tsv`, `.json` (a list, or an object with a `papers` list),
`.jsonl`, `.parquet` (needs `pandas` and `pyarrow`).

Column mapping. The first match wins, and case and punctuation are ignored:

| Our field | Accepted columns |
| --- | --- |
| id | `paper_id`, `paperid`, `arxiv_id`, `id`, `uid`, `key`, `identifier` |
| title | `title`, `paper_title`, `name`, `heading` |
| authors | `authors`, `author`, `authors_parsed`, `creator`, `contributors` |
| text | `abstract`, `summary`, `description`, `text`, `full_text`, `body`, `content` |
| date | `published`, `publication_date`, `published_date`, `date`, `year`, `updated`, `created` |
| url | `url`, `link`, `paper_url`, `arxiv_url`, `pdf_url`, `doi_url` |
| doi | `doi`, `digital_object_identifier` |
| venue | `journal`, `venue`, `source`, `publisher`, `conference` |
| categories | `categories`, `category`, `subject`, `field`, `topics` |

Rules:

- `title` and `text` are required. If either column is missing, the loader stops
  and lists the columns it did find.
- A row without a title or without text is skipped and counted.
- If no row is usable, the loader stops. It never falls back to demo papers.
- Real sources get `synthetic: false`, so the report has no synthetic warning.
- Authors split on `;`, `|` or ` and `. Lists from JSON are accepted.
- Year comes from the date column. The URL comes from the URL column, else the
  DOI, else the arXiv id.
- IDs look like `arxiv-2407.17706`, so they stay the same across runs.

`data/quantum_papers.csv` holds 20 real arXiv papers, fetched with
`tools/fetch_arxiv_dataset.py`. Use it to test the pipeline before your Kaggle
file is ready. Point `--library` at your Kaggle file for the real run.

## Tests

```bash
python -m pytest -q
```

170 tests cover the parser (including a real PDF), the library, the dataset
loader (CSV, JSON, JSONL, Parquet, every error case), every verdict rule, the semantic path (paraphrase, extrapolation, contradiction, threshold, fallback,
citation markers, an exact copy that beats a noisy passage),
the rewrite, IEEE formatting and lint, typography detection, the PDF (links,
font size, no missing glyphs), the HTML chips, the synthesis (structure, length,
verbatim quotes, drops, exports), and the real-data run end to end.

## Honest limits

- The demo folder `fixtures/demo_library` is synthetic and is used only by the
  tests. Do not pass it to a demo.

- Matching is word based, not meaning based. A claim that paraphrases a source
  with different words can end up `unverifiable`. A model layer can come later,
  but it must not replace the quote check.
- **The demo library is synthetic.** Its sources are marked `synthetic: true`
  and the report warns about them. Wire a real library (arXiv, Crossref) before
  the demo.
- The tool checks the library, not all of quantum literature. Coverage is
  printed with every report.
- A simulator result is not hardware evidence. Reports must say so.
- The revised paper keeps the user's sentences. It does not rewrite for style,
  and it does not add paragraphs.
- A scanned PDF has no text to read. Use a text PDF.
- A DOI link cannot open a page inside the paper. Only arXiv and direct PDF
  links can.
