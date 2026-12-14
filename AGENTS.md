# Project Context — Quantum Research Copilot

Hackathon: Intrino / Quantum Learn-a-Thon.
Track: **08 — Agentic AI in Quantum Computing**.
Status: concept agreed, no code written yet.

## One-line pitch

An AI research environment for quantum computing: it reads quantum research,
turns a research question into an executable quantum experiment, runs it in a
simulator, and explains what the results mean — with evidence and a
reproducible record.

## Official track statement (Track 08)

"An AI agent that plans, builds and fixes quantum circuits."

Problem statement: Designing optimal quantum circuits, selecting
error-mitigation strategies and transpiling for specific hardware topologies
needs deep domain expertise. Design a visual tutorial that shows an
**autonomous AI agent workflow** that generates, optimises and debugs quantum
circuits.

Key visual requirements (must be visible on screen):

1. Map the agentic loop: Plan → Generate Circuit → Simulate/Execute →
   Analyze Noise/Depth → Refine.
2. Show an LLM/RL agent taking a natural-language prompt, e.g. "Create a
   3-qubit GHZ state optimised for linear hardware connectivity".
3. Show SWAP insertion to match a hardware coupling map, and a visible
   reduction in CNOT count.

Track keywords: LLM / RL agents, transpilation, coupling maps, SWAP insertion,
GHZ.

Hard event constraint: the entry must be an **interactive visual learning
experience**. A research chatbot or paper-search app alone is not enough. The
simulator and the visual experiment interface must be central.

## The product thesis

Quantum research is hard because these steps are disconnected: understanding a
concept, finding reliable sources, writing the mathematics, implementing it,
simulating it, and interpreting results. The product connects all of them.

Defining capability: **research question → executable experiment → verified
findings**.

## The Quantum Research Loop (core UX)

1. Discover — find relevant papers, docs and standard algorithms.
2. Understand — extract maths, assumptions, algorithm structure, research gaps.
3. Hypothesise — turn the question into a testable experiment.
4. Build — generate a circuit and validate it.
5. Simulate — run with configurable qubits, shots, noise, parameters.
6. Investigate — analyse counts, probabilities, state vectors, fidelity,
   resource cost.
7. Conclude — compare results with the hypothesis and the literature.
8. Reproduce — save code, circuit, config, simulator version, results,
   citations.

## Scope decision (build this, no more)

Three excellent end-to-end experiments:

| Experiment | Shows |
| --- | --- |
| Bell states / entanglement | circuit generation, state inspection, measurement |
| Grover's algorithm | algorithm generation, amplitude amplification, success probability |
| Variational quantum circuits | parameter optimisation, convergence, gradient analysis |

Then layer on: paper retrieval, maths explanation, AI circuit generation,
simulation-backed answers, experiment comparison, reproducible reports.

Priority features: circuit generation (essential), circuit validation
(essential), real-time simulation (essential), result interpretation
(essential), research intelligence (high), maths reasoning (high), experiment
comparison (high), reproducible notebooks (high), research-gap exploration
(medium), AI research reports (medium).

## Agentic requirements

The agent must be visibly agentic, not a scripted answer:
plan experiments, pick algorithms, generate circuits, execute, detect failed
runs, change parameters, compare runs, explain surprises, suggest the next
experiment. The execution trace is a UI requirement — the user sees what was
planned, what ran, what failed and why.

## Stretch differentiator: Research-to-Experiment

Open a paper, select a concept, press "Reproduce this experiment". The agent
extracts the method, lists missing implementation details, builds an executable
approximation, states its assumptions, runs it, compares with the paper's
reported numbers, and writes a reproducibility report. Be honest in the UI:
label each result as *exact reproduction* or *approximation*.

## Evidence rules (do not break these)

- Every experiment stores its configuration and simulator version.
- Every result links back to the run that produced it.
- Every research claim links to a source or to a calculation.
- Reports separate **established literature** from **new simulation results**.
- Never claim to solve the lack of quantum research data. Use existing
  literature as the knowledge layer, and simulations as reproducible
  computational evidence. A simulator cannot produce empirical evidence about
  real hardware.

## Rejected / alternative directions

- **QML Playground** — a focused QML teaching sandbox. Kept only as one
  possible experiment environment inside the bigger product.
- **QML Failure Lab** — narrower; weaker as a hackathon entry and as a
  product.
- **Track 01 — Quantum AI** — only if the product were narrowed to quantum
  machine learning (VQCs, QSVMs).

## Feature focus (decided by the team)

- **AI orchestration**: use 2–3 open-source models and 2 closed-source models
  behind one router. Each agent step shows which model did it.
- **UI**: keep it simple. Two modes only — **Chat** and **Agent**. No complex
  dashboards.
- **Design inspiration**:
  - Heptabase — nested collections, table view with typed columns, status
    pills (Verified / Needs source, Mastered / Learning / To learn), linked
    notes.
  - Explore Science (Rosa) — a chat that reads your attached files, cites the
    exact source, and says plainly what it cannot see.
  - RoboAI-style dark shell — left sidebar, New chat, recent list, model
    picker, attach, voice.
- **Simulation is central**: show the circuit diagram, gates, depth, and the
  qubit states / measurement counts.
- **Chatbot**: attach files, translate natural language into tasks, open the
  simulator environment. Voice only if time permits.
- **Six must-haves**: research paper retrieval, mathematical explanations, AI
  circuit generation, simulation-backed answers, experiment comparisons,
  reproducible reports.

## My role in this build

I own **Experiment comparisons** and **Reproducible reports**. In this project
those two names mean:

1. **Comparison** = the user uploads their own quantum research paper. The agent
   finds the verified papers that cover the same claims, and marks each claim
   `Supported`, `Partially supported`, `Contradicted`, `Unverifiable` or
   `Needs source`. Literature is the baseline; a `Contradicted` verdict needs a
   verbatim quote, and two sources when they clash.
2. **Report** = two documents from one claim ledger:
   - a review PDF that matches the user's own paper typography (font, size,
     margins), with a citation after every finding;
   - a **rewritten version of the user's paper**, built from the user's paper
     and the earlier papers, with citations in **IEEE format** and a lint gate
     that must pass before export.

   Both carry a stable Report ID and a reproducible manifest.

Simulation run comparison stays as supporting evidence only.
Full design: `docs/MY-ROLE.md`. Read it before writing code.

Guardrail: every finding must carry a verbatim quote from a fetched source.
No quote, no verdict.

## Build status

Role 1 (comparison) is built as `qcompare/`: parsing, anchors, evidence, rule
verdicts, citation integrity, markdown and HTML reports.
Run `python -m qcompare compare fixtures/demo_paper.txt --library
fixtures/demo_library --out out/demo`.

Role 2 (revised paper) is built as `qpaper/`: typography detection, rewrite from
the claim ledger, IEEE formatting with a lint gate, PDF with linked citation
chips and source cards, HTML preview with hover cards, `citations.json` and
`changelog.csv`.
Run `python -m qpaper build fixtures/demo_paper_styled.pdf --library
fixtures/demo_library --out out/paper`.

The library loader (`qcompare/dataset.py`) reads a real research-paper dataset:
CSV, TSV, JSON, JSONL or Parquet, with column aliases for title, authors,
abstract, date, id, URL and DOI. A missing, empty or unusable dataset raises an
error; there is no silent fallback to demo papers. Real sources get
`synthetic: false`, so the report has no synthetic warning.

`data/quantum_papers.csv` holds 20 real arXiv papers, fetched with
`tools/fetch_arxiv_dataset.py`. `fixtures/real_paper_demo.txt` is built from
three of their abstracts with `tools/make_real_demo_paper.py`, so the real-data
path can be tested end to end.

Claim verification is semantic by default (`qcompare/semantic.py`): an embedding
model retrieves the closest source sentences, then an NLI cross-encoder scores
entailment, contradiction and neutral. A claim is `supported` only above 0.70
entailment with a 0.15 margin over neutral, and only when no rule guard fires
(numbers, scaling, direction, absolute words). Everything else is
`unverifiable`. `--engine lexical` keeps the old word matching, and `auto` falls
back to it with a warning when the model cannot load.

`qpaper synthesise` (`qpaper/synthesise.py`) writes a new paper from the
dataset: seven sections with word budgets, about 2,900 words, IEEE references,
LaTeX math in `paper.tex` and `paper.md`. Only verbatim quotes with a citation
enter the draft; the verifier drops any sentence it cannot ground. Exports:
markdown, LaTeX, PDF, HTML, `citations.json`, `manifest.json`.

Tests: `python -m pytest -q` (170 pass). `fixtures/demo_library` is synthetic and
only for tests; every report about it says so. `tools/make_sample_pdf.py` builds
the styled sample paper used for the typography test.

## Build rules

- Keep the demo honest: label every statement as literature, simulation result,
  or agent claim.
- Comparison only works on runs of the same experiment and the same schema.
- Reports must contain raw artefacts (config, QASM, counts, versions), not only
  prose.

## Open questions

- Stack not chosen yet (Qiskit vs. other simulator; web front end framework).
- Which open-source and closed-source models the router will use.
- Whether the LLM planner runs live or with a recorded fallback for the demo.
- Which paper to use for the Research-to-Experiment demo.
- Who records runs: my code, or the simulation owner's code calling my recorder.
