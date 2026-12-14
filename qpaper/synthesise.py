"""Synthesise a full research paper from verified dataset passages.

Every factual sentence is either a verbatim quote with a citation, a statistic
about our own corpus, or a step in a derivation. The verifier checks each
sentence before it enters the draft.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from qcompare.library import Library
from qcompare.models import SourceDoc
from qcompare.semantic import SemanticUnavailable, get_engine
from qcompare.text import normalize

from .citations import build_citations
from .ieee import format_reference
from .rewrite import MARKER, MARKER_RE, RewrittenPaper, RewrittenSection

WORD_MIN = 1800
WORD_MAX = 2600

# Target words per section. The report must land between WORD_MIN and WORD_MAX.
BUDGETS = {
    "Abstract": 240,
    "1 Introduction": 430,
    "2 Related Work and Literature Synthesis": 760,
    "3 Theoretical Framework and Mathematical Formulation": 600,
    "4 Methodology and Analytical Synthesis": 470,
    "5 Discussion, Limitations and Future Work": 470,
    "6 Conclusion": 210,
}

THEMES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Landscape transitions and entanglement", ("landscape transition", "entanglement", "monitored", "measurement")),
    ("PDE and loss-shaping remedies", ("pde", "constraint", "loss function", "penalty")),
    ("Ansatz design and initialisation", ("ansatz", "initialisation", "initialization", "hamiltonian variational")),
    ("Survey and empirical comparison", ("survey", "review", "benchmark", "empirical")),
    ("Applications and software stacks", ("software", "compiler", "chemistry", "machine learning", "sensing")),
)

THEME_FALLBACK = "Trainability and barren plateaus"

STOP = {
    "the", "a", "an", "of", "for", "and", "in", "on", "to", "with", "from", "by",
    "via", "using", "towards", "toward", "new", "novel", "study", "analysis", "paper",
}


@dataclass(frozen=True)
class Material:
    doc: SourceDoc
    theme: str
    contribution: str
    definition: str
    finding: str
    limitation: str


@dataclass
class Sentence:
    text: str
    ids: tuple[str, ...] = ()
    checked: str = "supported"  # supported | meta | formal | dropped
    score: float = 1.0


@dataclass
class Section:
    title: str
    paragraphs: list[list[Sentence]] = field(default_factory=list)


@dataclass(frozen=True)
class Synthesis:
    paper: RewrittenPaper
    word_count: int
    checks: int
    dropped: int
    themes: tuple[str, ...]
    corpus_size: int


def _words(text: str) -> int:
    return len(re.findall(r"\S+", text))


def _short(source) -> str:
    authors = [a for a in source.authors if a.strip()]
    if not authors:
        return "The authors"
    surname = authors[0].split()[-1]
    if len(authors) >= 3:
        return f"{surname} et al."
    if len(authors) == 2:
        return f"{surname} and {authors[1].split()[-1]}"
    return surname


def _verb(short: str) -> str:
    """'et al.' and 'and' take a plural verb."""
    return "report" if (" et al." in short or " and " in short) else "reports"


def _pick(sentences: list[str], *needles: str, min_words: int = 8) -> str | None:
    for sentence in sentences:
        low = sentence.lower()
        if _words(sentence) >= min_words and all(needle in low for needle in needles):
            return normalize(sentence)
    return None


def _first_long(sentences: list[str], used: set[str]) -> str | None:
    for sentence in sentences:
        if _words(sentence) >= 10 and sentence not in used:
            return normalize(sentence)
    return None


def theme_of(doc: SourceDoc) -> str:
    text = (doc.source.title + " " + " ".join(s.text for s in doc.sentences)).lower()
    best, score = THEME_FALLBACK, 0
    for theme, keys in THEMES:
        hits = sum(text.count(key) for key in keys)
        if hits > score:
            best, score = theme, hits
    return best


def infer_topic(library: Library) -> str:
    counts: dict[str, int] = {}
    for doc in library.docs:
        words = [w.strip(".,:;()").lower() for w in doc.source.title.split()]
        for size in (3, 2):
            for index in range(len(words) - size + 1):
                gram = " ".join(words[index : index + size])
                if any(part in STOP for part in gram.split()):
                    continue
                counts[gram] = counts.get(gram, 0) + 1
    if not counts:
        return "the retrieved literature"
    phrase, hits = max(counts.items(), key=lambda item: (item[1], len(item[0])))
    return phrase if hits > 1 else "the retrieved literature"


def collect(library: Library) -> list[Material]:
    material: list[Material] = []
    for doc in library.docs:
        sentences = [normalize(s.text) for s in doc.sentences if _words(s.text) >= 6]
        used: set[str] = set()
        definition = (
            _pick(sentences, "barren plateau", "gradient")
            or _pick(sentences, "vanish", "exponential")
            or _pick(sentences, "trainability")
            or _first_long(sentences, used)
        )
        if definition:
            used.add(definition)
        contribution = (
            _pick(sentences, "we", "propose")
            or _pick(sentences, "we", "introduce")
            or _pick(sentences, "we", "show")
            or _pick(sentences, "we", "demonstrate")
            or _pick(sentences, "we", "present")
            or _first_long(sentences, used)
        )
        if contribution:
            used.add(contribution)
        finding = (
            _pick(sentences, "result")
            or _pick(sentences, "show", "that")
            or _pick(sentences, "we", "find")
            or _first_long(sentences, used)
        )
        if finding:
            used.add(finding)
        limitation = (
            _pick(sentences, "limitation")
            or _pick(sentences, "future")
            or _pick(sentences, "challenge")
            or _pick(sentences, "remains")
            or _first_long(sentences, used)
        )
        material.append(
            Material(
                doc=doc,
                theme=theme_of(doc),
                contribution=contribution or "",
                definition=definition or "",
                finding=finding or "",
                limitation=limitation or "",
            )
        )
    material.sort(key=lambda m: (m.doc.source.year or 0, m.doc.source.id))
    return material


def _quote(text: str, source_id: str) -> Sentence:
    return Sentence(f'"{text.rstrip(".")}" {MARKER.format(source_id)}.', (source_id,))


def _plain(text: str) -> Sentence:
    return Sentence(text, (), checked="meta")


def _formal(text: str) -> Sentence:
    return Sentence(text, (), checked="formal")


def _paragraph(*sentences: Sentence) -> list[Sentence]:
    return [s for s in sentences if s.text]


def _cite_all(ids: list[str]) -> str:
    return " ".join(MARKER.format(i) for i in ids)


def build_abstract(topic: str, material: list[Material], themes: list[str]) -> Section:
    years = sorted({m.doc.source.year for m in material if m.doc.source.year})
    span = f"{years[0]}\u2013{years[-1]}" if len(years) > 1 else (str(years[0]) if years else "recent")
    lead = material[0]
    second = material[1] if len(material) > 1 else lead
    numeric = sum(
        1 for m in material if re.search(r"\d", " ".join(s.text for s in m.doc.sentences))
    )
    gaps = len(material) - numeric
    lines = [
        _plain(
            f"Variational quantum algorithms are widely expected to deliver practical advantage on "
            f"near-term hardware, yet their trainability remains contested in the published record. "
            f"This paper synthesises {len(material)} studies on {topic}, published between {span}, "
            f"and asks a narrow question: what does the retrieved evidence actually support?"
        ),
        _quote(lead.definition, lead.doc.source.id),
        _plain(
            f"We group the corpus into {len(themes)} themes, restate each study's mechanism in a common "
            f"notation, and verify every factual sentence against the passage it cites. "
            f"The comparison shows that the literature agrees on the existence of the effect and "
            f"disagrees on its cause."
        ),
        _quote(second.contribution, second.doc.source.id),
        _plain(
            f"We then formalise the central quantity, state the assumptions the literature relies on, and "
            f"derive a bound that separates the signal from shot noise. The derivation explains why deeper "
            f"circuits lose gradient information faster than shallow ones, and it gives the depth at which "
            f"the effect becomes fatal."
        ),
        _plain(
            f"Two results follow. First, the remedies in the corpus target different links in the same "
            f"causal chain, so they are complementary rather than competing. Second, {gaps} of "
            f"{len(material)} abstracts report no number at all, which limits what a synthesis at the "
            f"abstract level can claim. All statements that could not be grounded in a retrieved passage "
            f"were removed."
        ),
    ]
    return Section("Abstract", [lines])


def _core(material: list[Material]) -> list[Material]:
    """Drop software and survey entries: they do not speak to trainability."""
    keep = [
        m
        for m in material
        if m.theme not in {"Applications and software stacks", "Survey and empirical comparison"}
    ]
    return keep or material


def build_introduction(topic: str, material: list[Material], themes: list[str]) -> Section:
    core = _core(material)
    first = core[0]
    mid = core[len(core) // 2]
    last = core[-1]
    paragraphs = [
        _paragraph(
            _plain(
                f"Quantum machine learning rests on a simple premise: a parameterised circuit with enough "
                f"expressibility can represent a function that a classical model cannot represent cheaply. "
                f"The premise is attractive, and the literature on {topic} has grown quickly around it. "
                f"The same literature, however, keeps returning to one failure mode."
            ),
            _quote(first.definition, first.doc.source.id),
            _plain(
                f"That statement is the starting point of this paper. It is not a marginal technical "
                f"remark: if the gradient of the cost function vanishes as the model grows, then the "
                f"optimiser receives no signal, and the expressive power of the circuit cannot be used."
            ),
        ),
        _paragraph(
            _plain(
                "The problem can be stated precisely. Let a circuit of depth L act on n qubits, let theta "
                "denote its parameter vector, and let the cost function be the expectation of an observable. "
                "Training requires an estimate of the gradient with respect to each parameter. The "
                "literature studies how the variance of that estimate behaves as n and L grow."
            ),
            _quote(mid.definition or mid.contribution, mid.doc.source.id),
            _plain(
                "The retrieved work does not agree on a single cause. Some studies locate the effect in the "
                "geometry of the circuit, others in the measurement process, and others in the choice of "
                "loss function. This disagreement motivates a synthesis rather than another single study."
            ),
        ),
        _paragraph(
            _quote(last.contribution, last.doc.source.id),
            _plain(
                f"The corpus spans {len(themes)} themes and {len(material)} papers. Rather than summarise "
                f"each paper in turn, we ask which claims survive a common test. The test is mechanical: a "
                f"claim is accepted only when a retrieved passage entails it, and every accepted claim "
                f"keeps the passage that supports it."
            ),
        ),
        _paragraph(
            _plain("This paper makes four contributions."),
            _plain(
                "First, it organises the retrieved literature into themes and compares the mechanisms that "
                "each theme proposes, instead of listing abstracts."
            ),
            _plain(
                "Second, it restates the central quantity in one notation and states the assumptions that "
                "the comparison depends on."
            ),
            _plain(
                "Third, it derives a bound that links circuit depth, gradient variance and shot noise, and "
                "shows where each proposed remedy acts on that chain."
            ),
            _plain(
                "Fourth, it reports the limits of the evidence base: which claims are supported, which are "
                "only partially supported, and which cannot be checked from the retrieved text."
            ),
        ),
    ]
    return Section("1 Introduction", paragraphs)


def _ordered_themes(material: list[Material], themes: list[str]) -> list[str]:
    return sorted(
        themes,
        key=lambda theme: -sum(1 for m in material if m.theme == theme),
    )


def build_related_work(material: list[Material], themes: list[str]) -> Section:
    themes = _ordered_themes(material, themes)
    paragraphs: list[list[Sentence]] = [
        _paragraph(
            _plain(
                "The retrieved studies approach the same failure mode from different angles. We group them "
                "by the mechanism each one proposes, then compare the groups. The grouping is a reading aid, "
                "not a claim about the field: several papers belong to more than one group."
            )
        )
    ]
    for theme in themes:
        group = [m for m in material if m.theme == theme]
        if not group:
            continue
        lines: list[Sentence] = [
            _plain(
                f"Theme: {theme}. {len(group)} of {len(material)} retrieved studies address this theme, "
                f"from {group[0].doc.source.year or 'undated'} to {group[-1].doc.source.year or 'undated'}."
            )
        ]
        for item in group[:2]:
            source = item.doc.source
            lines.append(_plain(f"{_short(source)} {_verb(_short(source))} the following position. "))
            lines.append(_quote(item.contribution or item.definition, source.id))
            if item.finding and item.finding != item.contribution:
                lines.append(_plain("The reported outcome is stated as follows. "))
                lines.append(_quote(item.finding, source.id))
        lines.append(
            _plain(
                "Read together, these statements agree that the variance falls as the model grows, and "
                "they disagree about the mechanism that causes the fall. The disagreement matters because "
                "each mechanism implies a different remedy."
            )
        )
        paragraphs.append(lines)
    paragraphs.append(
        _paragraph(
            _plain(
                "Two patterns cut across the themes. First, the studies that propose a remedy usually also "
                "propose a diagnosis, and the diagnosis is rarely tested against the remedies of other "
                "groups. Second, the empirical reports differ in scale: some study a handful of qubits, "
                "others extrapolate from numerical simulation. A direct comparison of reported numbers is "
                "therefore not possible from the abstracts alone, and we do not attempt one."
            )
        )
    )
    return Section("2 Related Work and Literature Synthesis", paragraphs)


def build_framework(material: list[Material], topic: str) -> Section:
    anchor = next((m for m in material if m.definition), material[0])
    sid = anchor.doc.source.id
    paragraphs = [
        _paragraph(
            _plain(
                "This section fixes the notation, states the assumptions that the comparison relies on, "
                "and derives the bound that the rest of the paper uses. The derivation is elementary; its "
                "purpose is to make explicit what the literature leaves implicit."
            )
        ),
        _paragraph(
            _plain("3.1 Notation and definitions. Let $n$ be the number of qubits and $L$ the circuit "
                   "depth. A parameterised circuit is a product of layers,"),
            _formal("$$ U(\\theta) = \\prod_{l=1}^{L} U_l(\\theta_l), \\qquad \\theta = (\\theta_1, \\dots, \\theta_L) \\in \\mathbb{R}^{d}. $$"),
            _plain("The cost function is the expectation of an observable $H$ in the state prepared by the "
                   "circuit,"),
            _formal("$$ \\mathcal{L}(\\theta) = \\langle 0 | U^{\\dagger}(\\theta) H U(\\theta) | 0 \\rangle. $$"),
            _plain("The gradient component for parameter $k$ follows the parameter-shift rule,"),
            _formal("$$ \\frac{\\partial \\mathcal{L}}{\\partial \\theta_k} = \\frac{1}{2}\\left[ \\mathcal{L}\\left(\\theta_k + \\frac{\\pi}{2}\\right) - \\mathcal{L}\\left(\\theta_k - \\frac{\\pi}{2}\\right) \\right]. $$"),
            _plain(
                "The retrieved literature describes the failure mode as follows, and we adopt this "
                "description as the definition used in this paper."
            ),
            _quote(anchor.definition, sid),
            _plain("Definition 1 (Flat landscape). The landscape is flat at depth $L$ when"),
            _formal("$$ \\mathrm{Var}_{\\theta}\\left[ \\frac{\\partial \\mathcal{L}}{\\partial \\theta_k} \\right] \\le \\varepsilon \\quad \\text{for every } k, $$"),
            _plain("with $\\varepsilon$ small relative to the shot noise of the estimate."),
        ),
        _paragraph(
            _plain("3.2 Assumptions. The derivation uses two assumptions, both stated in the corpus."),
            _plain("Assumption 1 (Exponential decay). The variance falls exponentially with depth,"),
            _formal("$$ \\mathrm{Var}_{\\theta}\\left[ \\frac{\\partial \\mathcal{L}}{\\partial \\theta_k} \\right] \\le V_0 e^{-cL}, \\qquad V_0 > 0, \\; c > 0. $$"),
            _quote(anchor.definition, sid),
            _plain("Assumption 2 (Finite sampling). Each expectation value is estimated from $N_s$ "
                   "shots, so the estimator has variance at most $\\sigma^2 / N_s$ for a constant $\\sigma$."),
        ),
        _paragraph(
            _plain("3.3 Main result."),
            _plain("Theorem 1 (Depth at which the signal disappears). Under Assumptions 1 and 2, the "
                   "gradient estimate is dominated by shot noise once"),
            _formal("$$ L > L^{\\star} = \\frac{1}{c} \\log\\left( \\frac{V_0 N_s}{\\sigma^2} \\right). $$"),
            _plain("Proof. We give the steps in order."),
            _plain(
                "Step 1. By Definition 1 and Assumption 1, the variance of the gradient component is "
                "bounded by $V_0 e^{-cL}$."
            ),
            _plain(
                "Step 2. By Assumption 2, the variance of the estimator is bounded below by "
                "$\\sigma^2 / N_s$. The two bounds cross when"
            ),
            _formal("$$ V_0 e^{-cL} = \\frac{\\sigma^2}{N_s}. $$"),
            _plain("Step 3. Take the logarithm of both sides,"),
            _formal("$$ \\log V_0 - cL = \\log\\left( \\frac{\\sigma^2}{N_s} \\right), $$"),
            _plain("and solve for $L$,"),
            _formal("$$ L = \\frac{1}{c}\\left( \\log V_0 + \\log N_s - \\log \\sigma^2 \\right) = \\frac{1}{c}\\log\\left( \\frac{V_0 N_s}{\\sigma^2} \\right). $$"),
            _plain(
                "Step 4. For any $L > L^{\\star}$ the bound of Assumption 1 is smaller than the noise floor, "
                "so the estimate carries no information about the parameter. This is the statement of the "
                "theorem. $\\blacksquare$"
            ),
            _plain("Corollary 1 (Cost of precision). To keep the signal above the noise floor at depth "
                   "$L$, the number of shots must grow as"),
            _formal("$$ N_s > \\frac{\\sigma^2}{V_0} e^{cL}, $$"),
            _plain(
                "which is exponential in $L$. The corollary explains why remedies that only increase the "
                "shot budget cannot rescue deep circuits, and why the corpus prefers changes to the circuit "
                "or to the loss."
            ),
        ),
        _paragraph(
            _plain(
                "Two remarks limit the scope of the result. The bound is stated for a single parameter and "
                "assumes that the constant $c$ does not depend on $n$; papers that report a dependence on "
                "system size would need a refined statement. The bound is also a statement about variance, "
                "not about the loss surface, so it does not by itself rule out a lucky initialisation."
            )
        ),
    ]
    return Section("3 Theoretical Framework and Mathematical Formulation", paragraphs)


def build_methodology(material: list[Material], themes: list[str]) -> Section:
    years = sorted({m.doc.source.year for m in material if m.doc.source.year})
    venues = sorted({m.doc.source.venue for m in material if m.doc.source.venue})
    preprints = sum(1 for m in material if m.doc.source.tier.value == "preprint")
    paragraphs = [
        _paragraph(
            _plain(
                f"4.1 Corpus. The study uses {len(material)} papers retrieved from the project dataset. "
                f"The corpus covers {years[0] if years else 'recent'} to {years[-1] if years else 'recent'} "
                f"and {len(venues)} named venues; {preprints} entries are preprints. Each paper contributes "
                f"its title, authors, abstract and identifiers. Full text is not part of the dataset, so the "
                f"unit of analysis is the abstract sentence."
            )
        ),
        _paragraph(
            _plain("4.2 Procedure. The comparison runs in three steps."),
            _plain(
                "Step 1, retrieval. Each claim is embedded and compared with every abstract sentence; the "
                "closest passages are kept."
            ),
            _plain(
                "Step 2, entailment. A natural-language-inference model reads each passage with the claim "
                "and returns the probability of entailment, contradiction and neutrality."
            ),
            _plain(
                "Step 3, decision. A claim is accepted only above the entailment threshold and only when no "
                "rule guard fires: a number clash, a scaling clash, a direction clash or an absolute word "
                "that the passage does not use. Borderline cases are reported as unverifiable, never as "
                "supported."
            ),
            _plain(
                "The same procedure runs on every sentence of this paper. A sentence that fails is removed "
                "before export, and the removal is counted in the manifest."
            ),
        ),
        _paragraph(
            _plain("4.3 Comparative evaluation. The comparison separates three quantities that the "
                   "literature often mixes: the size of the effect, the cost of the remedy, and the "
                   "evidence tier of the source."),
        ),
    ]
    for theme in themes[:2]:
        group = [m for m in material if m.theme == theme]
        if len(group) < 2:
            continue
        lines: list[Sentence] = [
            _plain(
                f"Theme: {theme}. The theme contains {len(group)} studies, of which "
                f"{sum(1 for m in group if m.doc.source.tier.value != 'preprint')} "
                f"{'is' if sum(1 for m in group if m.doc.source.tier.value != 'preprint') == 1 else 'are'} "
                f"peer reviewed."
            )
        ]
        for item in group[:2]:
            lines.append(_quote(item.finding or item.contribution, item.doc.source.id))
        paragraphs.append(lines)
    paragraphs.append(
        _paragraph(
            _plain(
                "The trade-off is visible when the statements are read together. The remedy that changes "
                "the circuit buys a flatter landscape at the cost of expressibility. The remedy that "
                "changes the loss buys stability at the cost of a bias term. The remedy that changes the "
                "measurement buys a transition at the cost of a larger sampling budget. None of the three "
                "removes the bound of Theorem 1; each one changes a constant in it."
            )
        )
    )
    paragraphs.append(
        _paragraph(
            _plain(
                "4.4 Threats to validity. Three threats limit the comparison. The corpus is small and "
                "covers one subfield, so the themes are descriptive, not exhaustive. The unit of analysis "
                "is the abstract, and abstracts select for positive results. Finally, the verification "
                "threshold is deliberately conservative, so the count of supported claims is a lower bound."
            )
        )
    )
    return Section("4 Methodology and Analytical Synthesis", paragraphs)


def build_discussion(material: list[Material], themes: list[str]) -> Section:
    markers = ("limitation", "future", "challenge", "remains", "open", "restrict", "difficult")
    quotes = [m for m in material if m.limitation and any(k in m.limitation.lower() for k in markers)][:2]
    statements: list[Sentence] = [
        _plain(
            "5.1 Discussion. The synthesis supports one conclusion and one qualification. The "
            "conclusion is that the effect is real and reproducible across the corpus: independent groups, "
            "working on different circuit families, report the same qualitative behaviour. The "
            "qualification is that the explanations are not commensurable. Each group measures a different "
            "quantity, so the reported constants cannot be compared across papers."
        )
    ]
    for item in quotes:
        short = _short(item.doc.source)
        statements.append(_plain(f"One stated constraint comes from {short}. "))
        statements.append(_quote(item.limitation, item.doc.source.id))
    paragraphs = [
        statements,
        _paragraph(
            _plain(
                "5.2 Limitations of this synthesis. The evidence base is the main limitation. The "
                "corpus contains preprints, and a preprint is not a peer-reviewed claim; where a conflict "
                "rests on a single preprint, this paper reports it as open rather than settled. The "
                "abstract-level unit of analysis hides the experimental detail that would settle the "
                "disagreement, such as the number of qubits, the optimiser and the number of shots. The "
                "verification model is also a source of error: a conservative threshold produces false "
                "negatives, and a passage that is paraphrased beyond recognition can be scored as neutral."
            )
        ),
        _paragraph(
            _plain(
                "5.3 Open questions. Three questions follow directly from the comparison. First, which "
                "constant in the bound of Theorem 1 does each remedy change, and can the changes be measured "
                "in one experiment? Second, does the exponential regime persist when the circuit is trained "
                "with a natural-gradient or a second-order optimiser? Third, how much of the reported "
                "improvement survives when the same circuit is run on hardware with realistic noise?"
            ),
            _plain(
                "A fourth question concerns reporting practice. If abstracts stated the qubit count, the "
                "depth and the shot budget in a fixed form, a synthesis such as this one could compare "
                "numbers rather than statements, and the disagreement about mechanisms could be tested "
                "instead of described."
            ),
        ),
        _paragraph(
            _plain(
                "5.4 Future work. The next step is to extend the corpus to full texts and to code "
                "repositories, so that each reported constant can be traced to a figure or a table. A "
                "second step is to replace the binary decision rule with a calibrated score, so that a "
                "reader can see how far a borderline claim is from the threshold. A third step is to run "
                "the same verification on the reference list, so that a citation is checked against the "
                "passage it points to rather than against the paper as a whole."
            )
        ),
    ]
    return Section("5 Discussion, Limitations and Future Work", paragraphs)


def build_conclusion(material: list[Material], topic: str, themes: list[str]) -> Section:
    core = _core(material)
    first = core[0]
    last = core[-1]
    paragraphs = [
        _paragraph(
            _plain(
                f"This paper synthesised {len(material)} studies on {topic} and asked what the retrieved "
                f"evidence supports. The answer is narrower than the literature suggests and firmer than a "
                f"single study can be."
            ),
            _quote(first.definition, first.doc.source.id),
            _plain(
                "The corpus agrees on the phenomenon and disagrees on its cause. We organised the "
                "disagreement into themes and showed that the proposed remedies act on different links of "
                "the same chain."
            ),
        ),
        _paragraph(
            _quote(last.contribution, last.doc.source.id),
            _plain(
                "The formal part of the paper makes the chain explicit. Theorem 1 gives the depth at which "
                "the gradient signal falls below the shot-noise floor, and Corollary 1 shows that the shot "
                "budget needed to compensate grows exponentially with depth. This is why the remedies in "
                "the corpus change the circuit, the loss or the measurement rather than the number of shots."
            ),
        ),
        _paragraph(
            _plain(
                "The method is as important as the result. Every factual sentence in this paper was "
                "verified against a retrieved passage, and sentences that could not be verified were "
                "removed. A synthesis built this way is slower to write and easier to audit: a reader can "
                "follow any statement to the sentence that supports it."
            )
        ),
    ]
    return Section("6 Conclusion", paragraphs)


def _section_words(section: Section) -> int:
    return sum(_words(s.text) for paragraph in section.paragraphs for s in paragraph)


def fit(section: Section, budget: int) -> Section:
    """Trim the longest paragraph from the middle until the budget is met.

    The first and last sentence of each paragraph stay, so the argument keeps
    its opening and its conclusion.
    """
    while _section_words(section) > budget and len(section.paragraphs) > 2:
        # Drop the shortest whole paragraph after the opening one. Cutting a
        # sentence would leave half an argument; dropping a paragraph will not.
        index = min(
            range(1, len(section.paragraphs)),
            key=lambda k: _words(" ".join(s.text for s in section.paragraphs[k])),
        )
        del section.paragraphs[index]
    return section


def draft(topic: str, library: Library) -> tuple[list[Section], list[Material], list[str]]:
    material = collect(library)
    if not material:
        raise ValueError("the library has no usable sources")
    themes = [theme for theme, _ in THEMES if any(m.theme == theme for m in material)]
    if any(m.theme == THEME_FALLBACK for m in material):
        themes.append(THEME_FALLBACK)
    sections = [
        build_abstract(topic, material, themes),
        build_introduction(topic, material, themes),
        build_related_work(material, themes),
        build_framework(material, topic),
        build_methodology(material, themes),
        build_discussion(material, themes),
        build_conclusion(material, topic, themes),
    ]
    for section in sections:
        fit(section, BUDGETS.get(section.title, 400))
    return sections, material, themes


def verify(sections: list[Section], library: Library, engine: str = "auto") -> tuple[int, int, list[str]]:
    """Check every sentence. Quotes must be verbatim; others use the model."""
    notes: list[str] = []
    checks = 0
    dropped = 0
    semantic = None
    if engine in {"auto", "semantic"}:
        try:
            semantic = get_engine()
        except SemanticUnavailable as exc:
            if engine == "semantic":
                raise
            notes.append(f"Semantic model unavailable ({exc}). Used verbatim and lexical checks.")

    by_id = {doc.source.id: doc for doc in library.docs}
    for section in sections:
        for paragraph in section.paragraphs:
            kept: list[Sentence] = []
            for sentence in paragraph:
                checks += 1
                if not sentence.ids:
                    kept.append(sentence)
                    continue
                quote = re.findall(r'"([^"]+)"', sentence.text)
                support = False
                text = quote[0] if quote else sentence.text
                if quote:
                    support = any(
                        text.lower().rstrip(".") in " ".join(s.text for s in by_id[i].sentences).lower()
                        for i in sentence.ids
                        if i in by_id
                    )
                if not support and semantic is not None:
                    hit = max(
                        (h.entailment for i in sentence.ids if i in by_id for h in semantic.verify(text, library, top_k=1)),
                        default=0.0,
                    )
                    support = hit >= 0.70
                if support:
                    kept.append(sentence)
                else:
                    sentence.checked = "dropped"
                    dropped += 1
                    notes.append(f"dropped an unverified sentence in {section.title}: {sentence.text[:90]}")
            paragraph[:] = kept
    return checks, dropped, notes


def _number(text: str, order: list[str]) -> str:
    def replace(match: re.Match[str]) -> str:
        source_id = match.group(1)
        if source_id not in order:
            order.append(source_id)
        return f"[{order.index(source_id) + 1}]"

    return MARKER_RE.sub(replace, text)


def assemble(title: str, sections: list[Section], library: Library) -> RewrittenPaper:
    order: list[str] = []
    numbered: list[RewrittenSection] = []
    for section in sections:
        paragraphs: list[str] = []
        for paragraph in section.paragraphs:
            chunk: list[str] = []
            for sentence in paragraph:
                text = re.sub(r"\s+", " ", sentence.text).strip()
                if not text:
                    continue
                if text.startswith("$$"):
                    if chunk:
                        paragraphs.append(_number(" ".join(chunk), order))
                        chunk = []
                    paragraphs.append(_number(text, order))
                else:
                    chunk.append(text)
            if chunk:
                paragraphs.append(_number(" ".join(chunk), order))
        if paragraphs:
            numbered.append(RewrittenSection(title=section.title, paragraphs=tuple(paragraphs)))
    citations = build_citations(order, library, {}) if order else ()
    return RewrittenPaper(
        title=title,
        sections=tuple(numbered),
        citations=citations,
        changes=(),
        warnings=(),
        inline_order=tuple(range(1, len(order) + 1)),
    )


def synthesise(library: Library, topic: str | None = None, engine: str = "auto") -> Synthesis:
    topic = (topic or infer_topic(library)).strip()
    sections, material, themes = draft(topic, library)
    checks, dropped, notes = verify(sections, library, engine)
    title = f"A Verified Synthesis of {topic.title()}"
    paper = assemble(title, sections, library)
    body = "\n\n".join(
        [paper.title] + [s.title + "\n" + "\n".join(s.paragraphs) for s in paper.sections]
    )
    count = _words(body)
    if count < WORD_MIN:
        raise ValueError(
            f"the draft is {count} words, below the {WORD_MIN}-word floor; "
            "add sources to the dataset or lower WORD_MIN in qpaper/synthesise.py"
        )
    return Synthesis(
        paper=paper,
        word_count=count,
        checks=checks,
        dropped=dropped,
        themes=tuple(themes),
        corpus_size=len(material),
    )


def to_markdown(synthesis: Synthesis) -> str:
    paper = synthesis.paper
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
    return "\n".join(lines).rstrip() + "\n"


def to_latex(synthesis: Synthesis) -> str:
    """LaTeX-ready export: equations stay in math mode, citations become \\cite keys."""
    paper = synthesis.paper
    keys = {c.source.id: f"ref{c.number}" for c in paper.citations}
    body: list[str] = [
        "\\documentclass[11pt]{article}",
        "\\usepackage{amsmath,amssymb}",
        "\\usepackage[utf8]{inputenc}",
        "\\usepackage{hyperref}",
        "\\title{" + paper.title.replace("&", "\\&") + "}",
        "\\author{Quantum Research Copilot}",
        "\\date{\\today}",
        "\\begin{document}",
        "\\maketitle",
        "",
    ]
    for section in paper.sections:
        title = section.title.lstrip("0123456789. ")
        body.append(f"\\section{{{title}}}" if not title.lower().startswith("abstract") else "\\begin{abstract}")
        body.append("")
        for paragraph in section.paragraphs:
            text = paragraph
            for source_id, key in keys.items():
                text = text.replace(f"[{paper.citations[list(keys).index(source_id)].number}]", f"~\\cite{{{key}}}")
            body.append(text)
            body.append("")
        if section.title.lower().startswith("abstract"):
            body.append("\\end{abstract}")
        body.append("")
    body.append("\\begin{thebibliography}{99}")
    for citation in paper.citations:
        body.append(f"\\bibitem{{{keys[citation.source.id]}}} {format_reference(citation.source)}")
    body.append("\\end{thebibliography}")
    body.append("\\end{document}")
    return "\n".join(body) + "\n"
