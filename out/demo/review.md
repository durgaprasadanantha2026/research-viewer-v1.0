# Comparison report — demo_paper

Report ID: `28c6fe723edda834`  |  Rule version: 1.0.0

Paper: `fixtures\demo_paper.txt`

## Summary

- Claims checked: 12
- Supported: 4  |  Partially supported: 2  |  Contradicted: 2
- Unverifiable: 3  |  Needs source: 1
- Severity: 4 error(s), 2 risk(s), 3 gap(s)
- Supported share: 33%

## Anchor set

- `src-grover` — A survey of Grover search (Placeholder, 2021, peer reviewed)
- `src-initialization` — Depth-aware initialization for variational circuits (Example, 2024, preprint)
- `src-noise` — Noise-aware simulation of variational circuits (Fixture, 2022, peer reviewed)
- `src-trainability` — Trainability of variational quantum circuits (Demo et al., 2023, peer reviewed)

## Findings

| # | Claim | Where | Type | Verdict | Severity | Evidence | Sources | How to fix |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Further work should test depth-aware initialization on real hardware [7]. | p.1 · Conclusion | statement | Unverifiable | Error | — | — | [7] is not in the reference list. Fix the citation. |
| 2 | Gradient variance increases with circuit depth for global cost functions [1]. | p.1 · Conclusion | scaling | Contradicted | Error | "The gradient variance vanishes exponentially in the number of qubits for global cost functions." [src-trainability] | src-trainability | Replace with: "The gradient variance vanishes exponentially in the number of qubits for global cost functions." [src-trainability] |
| 3 | Previous work reports that gradient variance decays linearly with circuit depth [1]. | p.1 · Introduction | scaling | Contradicted | Error | "Barren plateaus are regions where the variance of parameter gradients decays exponentially with circuit depth." [src-trainability] | src-trainability | Replace with: "Barren plateaus are regions where the variance of parameter gradients decays exponentially with circuit depth." [src-trainability] |
| 4 | Our optimizer reaches 99% accuracy on the benchmark [4]. | p.1 · Results | result | Unverifiable | Error | — | src-grover | [4] does not state this. Cite the source that does, or remove the claim. |
| 5 | Depth-aware initialization keeps the mean gradient magnitude informative in the shallow regime [2]. | p.1 · Abstract | statement | Partially supported | Risk | "Depth-aware initialization keeps the mean gradient magnitude close to its initial value in the shallow regime." [src-initialization] | src-initialization | Add the condition: "Depth-aware initialization keeps the mean gradient magnitude close to its initial value in the shallow regime." [src-initialization] |
| 6 | Depth-aware initialization improves the mean gradient magnitude by approximately 20% compared with random initialization [2]. | p.1 · Results | result | Partially supported | Risk | "Depth-aware initialization improves the mean gradient magnitude by approximately 20% in the shallow regime." [src-initialization] | src-initialization | Add the condition: "Depth-aware initialization improves the mean gradient magnitude by approximately 20% in the shallow regime." [src-initialization] |
| 7 | We assume a depolarizing noise model for all simulations. | p.1 · Method | assumption | Supported | Gap | "Under a depolarizing noise model the measured fidelity is 0.72 after 8 layers." [src-noise] | — | Add a citation for this statement: "Under a depolarizing noise model the measured fidelity is 0.72 after 8 layers." [src-noise] |
| 8 | Quantum advantage in chemistry has already been demonstrated on near-term hardware [5]. | p.1 · Introduction | statement | Unverifiable | Gap | — | — | No verified source found. Mark this as the authors' own observation, or add a source. |
| 9 | The circuit uses 12 qubits and 40 layers. | p.1 · Results | statement | Needs source | Gap | — | — | Add a citation, or state this as the authors' hypothesis. |
| 10 | Barren plateaus are regions where the variance of parameter gradients decays exponentially with circuit depth [1]. | p.1 · Abstract | scaling | Supported | OK | "Barren plateaus are regions where the variance of parameter gradients decays exponentially with circuit depth." [src-trainability] | src-trainability | No change. Keep the citation. |
| 11 | Under this model the measured fidelity is 0.72 after 8 layers [3]. | p.1 · Method | result | Supported | OK | "Under a depolarizing noise model the measured fidelity is 0.72 after 8 layers." [src-noise] | src-noise | No change. Keep the citation. |
| 12 | The mean gradient magnitude falls by three orders of magnitude between depth 4 and depth 12 [2]. | p.1 · Results | statement | Supported | OK | "The mean gradient magnitude falls by three orders of magnitude between depth 4 and depth 12." [src-initialization] | src-initialization | No change. Keep the citation. |

## Coverage and limits

- Claims: 12 | with evidence: 8 | with citation: 10
- References: 5 | resolved to a library source: 4
- This review checks statements against the library only. Absence of a source is not proof of an error.

### Warnings

- Library contains synthetic demo sources: src-grover, src-initialization, src-noise, src-trainability
- References not matched to a library source: [5]
- 4 claim(s) had no matching source sentence
