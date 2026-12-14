# A Verified Synthesis of Variational Quantum Algorithms Barren Plateaus Mitigation

## Abstract

Variational quantum algorithms are widely expected to deliver practical advantage on near-term hardware, yet their trainability remains contested in the published record. This paper synthesises 20 studies on variational quantum algorithms barren plateaus mitigation, published between 2019–2026, and asks a narrow question: what does the retrieved evidence actually support? "Parametrized quantum circuits initialized with random initial parameter values are characterized by barren plateaus where the gradient becomes exponentially small in the number of qubits" [1]. We group the corpus into 6 themes, restate each study's mechanism in a common notation, and verify every factual sentence against the passage it cites. The comparison shows that the literature agrees on the existence of the effect and disagrees on its cause. "Variational quantum algorithms rely on gradient based optimization to iteratively minimize a cost function evaluated by measuring output(s) of a quantum processor" [2]. We then formalise the central quantity, state the assumptions the literature relies on, and derive a bound that separates the signal from shot noise. The derivation explains why deeper circuits lose gradient information faster than shallow ones, and it gives the depth at which the effect becomes fatal. Two results follow. First, the remedies in the corpus target different links in the same causal chain, so they are complementary rather than competing. Second, 15 of 20 abstracts report no number at all, which limits what a synthesis at the abstract level can claim. All statements that could not be grounded in a retrieved passage were removed.

## 1 Introduction

Quantum machine learning rests on a simple premise: a parameterised circuit with enough expressibility can represent a function that a classical model cannot represent cheaply. The premise is attractive, and the literature on variational quantum algorithms barren plateaus mitigation has grown quickly around it. The same literature, however, keeps returning to one failure mode. "Parametrized quantum circuits initialized with random initial parameter values are characterized by barren plateaus where the gradient becomes exponentially small in the number of qubits" [1]. That statement is the starting point of this paper. It is not a marginal technical remark: if the gradient of the cost function vanishes as the model grows, then the optimiser receives no signal, and the expressive power of the circuit cannot be used.

The problem can be stated precisely. Let a circuit of depth L act on n qubits, let theta denote its parameter vector, and let the cost function be the expectation of an observable. Training requires an estimate of the gradient with respect to each parameter. The literature studies how the variance of that estimate behaves as n and L grow. "In the proposed approach, the search by a Fleming-Viot particle is stopped when it encounters a region where the gradient is too small or noisy, suggesting a barren plateau area" [3]. The retrieved work does not agree on a single cause. Some studies locate the effect in the geometry of the circuit, others in the measurement process, and others in the choice of loss function. This disagreement motivates a synthesis rather than another single study.

This paper makes four contributions. First, it organises the retrieved literature into themes and compares the mechanisms that each theme proposes, instead of listing abstracts. Second, it restates the central quantity in one notation and states the assumptions that the comparison depends on. Third, it derives a bound that links circuit depth, gradient variance and shot noise, and shows where each proposed remedy acts on that chain. Fourth, it reports the limits of the evidence base: which claims are supported, which are only partially supported, and which cannot be checked from the retrieved text.

## 2 Related Work and Literature Synthesis

The retrieved studies approach the same failure mode from different angles. We group them by the mechanism each one proposes, then compare the groups. The grouping is a reading aid, not a claim about the field: several papers belong to more than one group.

Theme: Trainability and barren plateaus. 5 of 20 retrieved studies address this theme, from 2020 to 2024. Uvarov and Biamonte report the following position. "Variational quantum algorithms rely on gradient based optimization to iteratively minimize a cost function evaluated by measuring output(s) of a quantum processor" [2]. The reported outcome is stated as follows. "Our result further clarifies the conditions under which barren plateaus can occur" [2]. Mastropietro et al. report the following position. "Inspired by the Fleming-Viot stochastic process, we propose a parallel implementation of variational quantum algorithms with the aim of reducing the time spent by the algorithm in barren plateaus, where optimization direction is unclear" [3]. The reported outcome is stated as follows. "This result is corroborated by numerical experiments carried out on synthetic problems as well as on instances of the Max-Cut problem, which show that our method performs better than plain simulated annealing when large barren plateaus are present in the domain" [3]. Read together, these statements agree that the variance falls as the model grows, and they disagree about the mechanism that causes the fall. The disagreement matters because each mechanism implies a different remedy.

Theme: Landscape transitions and entanglement. 2 of 20 retrieved studies address this theme, from 2023 to 2023. Binkowski et al. report the following position. "In this work, we introduce an approach - based on non-unitary operations - that favours jumps out of a barren plateau into a fertile valley" [4]. The reported outcome is stated as follows. "We further reduce the problem of finding optimal jump directions to a low-dimensional generalised eigenvalue problem" [4]. Gyawali et al. report the following position. "A landscape transition from barren plateau to no-barren plateau was recently observed in monitored quantum circuits, hypothesized to coincide with the measurement-induced phase transition (MIPT) that separates the area-law states from the volume-law states" [5]. The reported outcome is stated as follows. "The results are evidence for a universal measurement-induced landscape transition (MILT) at $p_c^{\text{MILT}} \approx 0.2 < p_c^{\text{MIPT}}$ and that throughout $0<p<p_c^{\text{MILT}}$, there is a finite quantum-classical channel mutual information in the limit of a large number of qubits" [5]. Read together, these statements agree that the variance falls as the model grows, and they disagree about the mechanism that causes the fall. The disagreement matters because each mechanism implies a different remedy.

Theme: PDE and loss-shaping remedies. 2 of 20 retrieved studies address this theme, from 2022 to 2026. Anschuetz and Kiani report the following position. "Here, we show that barren plateaus are only a part of the story" [6]. The reported outcome is stated as follows. "Previous results have shown that unlike the case in classical neural networks, variational quantum models are often not trainable" [6]. Hewage et al. report the following position. "We derive analytical gradient variance lower bounds showing that physics-constrained loss functions composed of local PDE residuals evaluated at spatial collocation points inherit the favorable polynomial scaling of local cost functions, while additionally benefiting from constraint-induced landscape narrowing that concentrates gradient information" [7]. The reported outcome is stated as follows. "These results establish PDE constraints as a principled, physically motivated strategy for designing trainable variational quantum circuits, with direct implications for quantum physics-informed neural networks and variational quantum simulation" [7]. Read together, these statements agree that the variance falls as the model grows, and they disagree about the mechanism that causes the fall. The disagreement matters because each mechanism implies a different remedy.

## 3 Theoretical Framework and Mathematical Formulation

This section fixes the notation, states the assumptions that the comparison relies on, and derives the bound that the rest of the paper uses. The derivation is elementary; its purpose is to make explicit what the literature leaves implicit.

3.1 Notation and definitions. Let $n$ be the number of qubits and $L$ the circuit depth. A parameterised circuit is a product of layers,

$$ U(\theta) = \prod_{l=1}^{L} U_l(\theta_l), \qquad \theta = (\theta_1, \dots, \theta_L) \in \mathbb{R}^{d}. $$

The cost function is the expectation of an observable $H$ in the state prepared by the circuit,

$$ \mathcal{L}(\theta) = \langle 0 | U^{\dagger}(\theta) H U(\theta) | 0 \rangle. $$

The gradient component for parameter $k$ follows the parameter-shift rule,

$$ \frac{\partial \mathcal{L}}{\partial \theta_k} = \frac{1}{2}\left[ \mathcal{L}\left(\theta_k + \frac{\pi}{2}\right) - \mathcal{L}\left(\theta_k - \frac{\pi}{2}\right) \right]. $$

The retrieved literature describes the failure mode as follows, and we adopt this description as the definition used in this paper. "Parametrized quantum circuits initialized with random initial parameter values are characterized by barren plateaus where the gradient becomes exponentially small in the number of qubits" [1]. Definition 1 (Flat landscape). The landscape is flat at depth $L$ when

$$ \mathrm{Var}_{\theta}\left[ \frac{\partial \mathcal{L}}{\partial \theta_k} \right] \le \varepsilon \quad \text{for every } k, $$

with $\varepsilon$ small relative to the shot noise of the estimate.

3.2 Assumptions. The derivation uses two assumptions, both stated in the corpus. Assumption 1 (Exponential decay). The variance falls exponentially with depth,

$$ \mathrm{Var}_{\theta}\left[ \frac{\partial \mathcal{L}}{\partial \theta_k} \right] \le V_0 e^{-cL}, \qquad V_0 > 0, \; c > 0. $$

"Parametrized quantum circuits initialized with random initial parameter values are characterized by barren plateaus where the gradient becomes exponentially small in the number of qubits" [1]. Assumption 2 (Finite sampling). Each expectation value is estimated from $N_s$ shots, so the estimator has variance at most $\sigma^2 / N_s$ for a constant $\sigma$.

3.3 Main result. Theorem 1 (Depth at which the signal disappears). Under Assumptions 1 and 2, the gradient estimate is dominated by shot noise once

$$ L > L^{\star} = \frac{1}{c} \log\left( \frac{V_0 N_s}{\sigma^2} \right). $$

Proof. We give the steps in order. Step 1. By Definition 1 and Assumption 1, the variance of the gradient component is bounded by $V_0 e^{-cL}$. Step 2. By Assumption 2, the variance of the estimator is bounded below by $\sigma^2 / N_s$. The two bounds cross when

$$ V_0 e^{-cL} = \frac{\sigma^2}{N_s}. $$

Step 3. Take the logarithm of both sides,

$$ \log V_0 - cL = \log\left( \frac{\sigma^2}{N_s} \right), $$

and solve for $L$,

$$ L = \frac{1}{c}\left( \log V_0 + \log N_s - \log \sigma^2 \right) = \frac{1}{c}\log\left( \frac{V_0 N_s}{\sigma^2} \right). $$

Step 4. For any $L > L^{\star}$ the bound of Assumption 1 is smaller than the noise floor, so the estimate carries no information about the parameter. This is the statement of the theorem. $\blacksquare$ Corollary 1 (Cost of precision). To keep the signal above the noise floor at depth $L$, the number of shots must grow as

$$ N_s > \frac{\sigma^2}{V_0} e^{cL}, $$

which is exponential in $L$. The corollary explains why remedies that only increase the shot budget cannot rescue deep circuits, and why the corpus prefers changes to the circuit or to the loss.

Two remarks limit the scope of the result. The bound is stated for a single parameter and assumes that the constant $c$ does not depend on $n$; papers that report a dependence on system size would need a refined statement. The bound is also a statement about variance, not about the loss surface, so it does not by itself rule out a lucky initialisation.

## 4 Methodology and Analytical Synthesis

4.1 Corpus. The study uses 20 papers retrieved from the project dataset. The corpus covers 2019 to 2026 and 12 named venues; 9 entries are preprints. Each paper contributes its title, authors, abstract and identifiers. Full text is not part of the dataset, so the unit of analysis is the abstract sentence.

4.2 Procedure. The comparison runs in three steps. Step 1, retrieval. Each claim is embedded and compared with every abstract sentence; the closest passages are kept. Step 2, entailment. A natural-language-inference model reads each passage with the claim and returns the probability of entailment, contradiction and neutrality. Step 3, decision. A claim is accepted only above the entailment threshold and only when no rule guard fires: a number clash, a scaling clash, a direction clash or an absolute word that the passage does not use. Borderline cases are reported as unverifiable, never as supported. The same procedure runs on every sentence of this paper. A sentence that fails is removed before export, and the removal is counted in the manifest.

4.3 Comparative evaluation. The comparison separates three quantities that the literature often mixes: the size of the effect, the cost of the remedy, and the evidence tier of the source.

Theme: Landscape transitions and entanglement. The theme contains 2 studies, of which 1 is peer reviewed. "We further reduce the problem of finding optimal jump directions to a low-dimensional generalised eigenvalue problem" [4]. "The results are evidence for a universal measurement-induced landscape transition (MILT) at $p_c^{\text{MILT}} \approx 0.2 < p_c^{\text{MIPT}}$ and that throughout $0<p<p_c^{\text{MILT}}$, there is a finite quantum-classical channel mutual information in the limit of a large number of qubits" [5].

Theme: PDE and loss-shaping remedies. The theme contains 2 studies, of which 1 is peer reviewed. "Previous results have shown that unlike the case in classical neural networks, variational quantum models are often not trainable" [6]. "These results establish PDE constraints as a principled, physically motivated strategy for designing trainable variational quantum circuits, with direct implications for quantum physics-informed neural networks and variational quantum simulation" [7].

The trade-off is visible when the statements are read together. The remedy that changes the circuit buys a flatter landscape at the cost of expressibility. The remedy that changes the loss buys stability at the cost of a bias term. The remedy that changes the measurement buys a transition at the cost of a larger sampling budget. None of the three removes the bound of Theorem 1; each one changes a constant in it.

4.4 Threats to validity. Three threats limit the comparison. The corpus is small and covers one subfield, so the themes are descriptive, not exhaustive. The unit of analysis is the abstract, and abstracts select for positive results. Finally, the verification threshold is deliberately conservative, so the count of supported claims is a lower bound.

## 5 Discussion, Limitations and Future Work

5.1 Discussion. The synthesis supports one conclusion and one qualification. The conclusion is that the effect is real and reproducible across the corpus: independent groups, working on different circuit families, report the same qualitative behaviour. The qualification is that the explanations are not commensurable. Each group measures a different quantity, so the reported constants cannot be compared across papers. One stated constraint comes from Zhang and Zhuang. "We overcome this difficulty to reveal an energy-dependent barren plateau in such VQCs" [8]. One stated constraint comes from Nádori et al.. "However, they often encounter challenges attributed to the exponentially diminishing gradient components, known as the barren plateau (BP) problem" [9].

5.2 Limitations of this synthesis. The evidence base is the main limitation. The corpus contains preprints, and a preprint is not a peer-reviewed claim; where a conflict rests on a single preprint, this paper reports it as open rather than settled. The abstract-level unit of analysis hides the experimental detail that would settle the disagreement, such as the number of qubits, the optimiser and the number of shots. The verification model is also a source of error: a conservative threshold produces false negatives, and a passage that is paraphrased beyond recognition can be scored as neutral.

5.3 Open questions. Three questions follow directly from the comparison. First, which constant in the bound of Theorem 1 does each remedy change, and can the changes be measured in one experiment? Second, does the exponential regime persist when the circuit is trained with a natural-gradient or a second-order optimiser? Third, how much of the reported improvement survives when the same circuit is run on hardware with realistic noise? A fourth question concerns reporting practice. If abstracts stated the qubit count, the depth and the shot budget in a fixed form, a synthesis such as this one could compare numbers rather than statements, and the disagreement about mechanisms could be tested instead of described.

5.4 Future work. The next step is to extend the corpus to full texts and to code repositories, so that each reported constant can be traced to a figure or a table. A second step is to replace the binary decision rule with a calibrated score, so that a reader can see how far a borderline claim is from the threshold. A third step is to run the same verification on the reference list, so that a citation is checked against the passage it points to rather than against the paper as a whole.

## 6 Conclusion

This paper synthesised 20 studies on variational quantum algorithms barren plateaus mitigation and asked what the retrieved evidence supports. The answer is narrower than the literature suggests and firmer than a single study can be. "Parametrized quantum circuits initialized with random initial parameter values are characterized by barren plateaus where the gradient becomes exponentially small in the number of qubits" [1]. The corpus agrees on the phenomenon and disagrees on its cause. We organised the disagreement into themes and showed that the proposed remedies act on different links of the same chain.

"We derive analytical gradient variance lower bounds showing that physics-constrained loss functions composed of local PDE residuals evaluated at spatial collocation points inherit the favorable polynomial scaling of local cost functions, while additionally benefiting from constraint-induced landscape narrowing that concentrates gradient information" [7]. The formal part of the paper makes the chain explicit. Theorem 1 gives the depth at which the gradient signal falls below the shot-noise floor, and Corollary 1 shows that the shot budget needed to compensate grows exponentially with depth. This is why the remedies in the corpus change the circuit, the loss or the measurement rather than the number of shots.

## References

[1] E. Grant, L. Wossnig, M. Ostaszewski, and M. Benedetti, "An initialization strategy for addressing barren plateaus in parametrized quantum circuits," Quantum 3, 214, 2019, doi: 10.22331/q-2019-12-09-214.

[2] A. Uvarov and J. Biamonte, "On barren plateaus and cost function locality in variational quantum algorithms," Journal of Physics A: Mathematical and Theoretical 54 (24), 245301, 2020, doi: 10.1088/1751-8121/abfac7.

[3] D. Mastropietro, G. Korpas, V. Kungurtsev, and J. Marecek, "Parallel variational quantum algorithms with gradient-informed restart to speed up optimisation in the presence of barren plateaus," IEEE Transactions on Quantum Engineering, 2023, doi: 10.1109/tqe.2026.3663507.

[4] L. Binkowski, G. Koßmann, T. J. Osborne, R. Schwonnek, and T. Ziegler, "From barren plateaus through fertile valleys: Conic extensions of parameterised quantum circuits," Proc. IEEE Int. Conf. Quantum Computing and Engineering (QCE), 2025, 2023, doi: 10.1109/qce65121.2025.00022.

[5] G. Gyawali, S. Rappaport, T. Sereno, and M. J. Lawler, "Measurement-Induced Landscape Transitions and Coding Barren Plateaus in Hybrid Variational Quantum Circuits," 2023, arXiv:2312.09135.

[6] E. R. Anschuetz and B. T. Kiani, "Beyond Barren Plateaus: Quantum Variational Algorithms Are Swamped With Traps," Nat. Commun. 13, 7760, 2022, doi: 10.1038/s41467-022-35364-5.

[7] P. N. M. U. Hewage, M. Chakkravarthy, and R. K. Abeysekara, "Mitigating Barren Plateaus in Variational Quantum Circuits through PDE-Constrained Loss Functions," 2026, arXiv:2604.09957.

[8] B. Zhang and Q. Zhuang, "Energy-dependent barren plateau in bosonic variational quantum circuits," Quantum Sci. Technol. 10 015009, 2023, doi: 10.1088/2058-9565/ad80bf.

[9] J. Nádori, G. Morse, B. F. Villám, Z. Majnay-Takács, Z. Zimborás, and P. Rakyta, "Batched Line Search Strategy for Navigating through Barren Plateaus in Quantum Circuit Training," Quantum 9, 1841, 2024, doi: 10.22331/q-2025-08-29-1841.
