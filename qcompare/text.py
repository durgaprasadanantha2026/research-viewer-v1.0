"""Text helpers: normalisation, sentence splitting, tokens, numbers."""

from __future__ import annotations

import re

ABBREVIATIONS = {
    "al",
    "e.g",
    "i.e",
    "fig",
    "figs",
    "eq",
    "eqs",
    "vs",
    "ref",
    "refs",
    "sec",
    "no",
    "vol",
    "pp",
    "dr",
    "prof",
    "approx",
    "cf",
    "et",
    "ed",
    "eds",
    "resp",
    "jr",
    "sr",
    "inc",
    "ltd",
    "max",
    "min",
    "tab",
    "eg",
    "ie",
}

STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "if", "then", "than", "that", "this",
    "these", "those", "there", "here", "of", "in", "on", "at", "to", "for",
    "from", "by", "with", "without", "as", "is", "are", "was", "were", "be",
    "been", "being", "it", "its", "we", "our", "ours", "they", "their", "them",
    "he", "she", "his", "her", "i", "you", "your", "not", "no", "can", "could",
    "may", "might", "must", "should", "would", "will", "shall", "do", "does",
    "did", "has", "have", "had", "also", "such", "which", "who", "whom",
    "whose", "when", "where", "while", "into", "over", "under", "about",
    "between", "through", "during", "more", "most", "very", "much", "many",
    "some", "any", "all", "both", "each", "other", "via", "per", "using",
    "used", "use", "show", "shows", "shown", "paper", "work", "results",
}

SCALING_WORDS = {
    "linear": "linear",
    "linearly": "linear",
    "exponential": "exponential",
    "exponentially": "exponential",
    "polynomial": "polynomial",
    "polynomially": "polynomial",
    "logarithmic": "logarithmic",
    "logarithmically": "logarithmic",
    "quadratic": "quadratic",
    "quadratically": "quadratic",
    "constant": "constant",
}

UP_WORDS = {"increase", "increases", "increasing", "grow", "grows", "growing", "higher", "larger", "rise", "rises", "improve", "improves", "improved"}
DOWN_WORDS = {"decrease", "decreases", "decreasing", "shrink", "shrinks", "smaller", "lower", "fall", "falls", "decay", "decays", "reduce", "reduces", "reduced", "vanish", "vanishes", "vanish"}

HEDGE_WORDS = {
    "may", "might", "can", "could", "suggest", "suggests", "suggesting",
    "indicate", "indicates", "appear", "appears", "likely", "possibly",
    "approximately", "about", "roughly", "often", "sometimes", "tend", "tends",
    "seem", "seems", "propose", "expect", "expected",
}

CONDITION_WORDS = {
    "when", "if", "within", "based", "depending", "regime",
    "shallow", "specific", "certain", "assuming", "provided", "unless",
    "only", "limited", "particular",
}

SPACE_RE = re.compile(r"\s+")
TOKEN_RE = re.compile(r"[a-z][a-z0-9\-]{1,}")
CITATION_MARKER = re.compile(r"\[[0-9,\s\-]+\]")
NUMBER_RE = re.compile(r"(?<![a-z0-9])(\d+(?:\.\d+)?)\s*(%|percent|qubits?|gates?|shots?|layers?|ns|ms|us|µs|s)?", re.IGNORECASE)


def normalize(text: str) -> str:
    """Collapse whitespace, fix line breaks and unify characters."""
    if not text:
        return ""
    text = text.replace("\u00a0", " ")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\u2013", "-").replace("\u2014", "-").replace("\u2212", "-")
    text = text.replace("\u2018", "'").replace("\u2019", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    text = re.sub(r"-\s*\n\s*", "", text)
    text = re.sub(r"\s*\n\s*", " ", text)
    return SPACE_RE.sub(" ", text).strip()


def split_sentences(text: str) -> list[str]:
    """Split text into sentences. Keeps 'et al.', 'Fig.' and '1.5' together."""
    text = normalize(text)
    out: list[str] = []
    buf: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        buf.append(ch)
        if ch in ".!?":
            j = i + 1
            while j < n and text[j] == " ":
                j += 1
            if j >= n:
                i += 1
                break
            nxt = text[j]
            head = "".join(buf[:-1])
            if ch == ".":
                prev_char = head[-1] if head else ""
                if prev_char.isdigit() and nxt.isdigit():
                    i += 1
                    continue
                if not (nxt.isupper() or nxt.isdigit() or nxt in "\"'(["):
                    i += 1
                    continue
                token_match = re.search(r"([A-Za-z.]+)$", head)
                token = (token_match.group(1).lower().rstrip(".") if token_match else "")
                if token and (token in ABBREVIATIONS or len(token) == 1):
                    i += 1
                    continue
            out.append(" ".join("".join(buf).split()).strip())
            buf = []
        i += 1
    tail = " ".join("".join(buf).split()).strip()
    if tail:
        out.append(tail)
    return [s for s in out if s]


def tokens(text: str) -> list[str]:
    return TOKEN_RE.findall(normalize(text).lower())


STEM_SUFFIXES = ("ations", "ation", "ings", "ing", "ies", "ied", "es", "ed", "s")


def stem(token: str) -> str:
    """Very light stemmer so 'gradients' matches 'gradient'."""
    for suffix in STEM_SUFFIXES:
        if token.endswith(suffix) and len(token) - len(suffix) >= 4:
            return token[: -len(suffix)]
    return token


def content_tokens(text: str) -> set[str]:
    return {stem(t) for t in tokens(text) if len(t) > 2 and t not in STOPWORDS}


def has_any_word(text: str, words: set[str]) -> bool:
    low = normalize(text).lower()
    for w in words:
        if re.search(rf"\b{re.escape(w)}\b", low):
            return True
    return False


def hedge_words(text: str) -> set[str]:
    low = normalize(text).lower()
    return {w for w in HEDGE_WORDS if re.search(rf"\b{re.escape(w)}\b", low)}


def has_condition(text: str) -> bool:
    low = normalize(text).lower()
    return any(re.search(rf"\b{re.escape(w)}\b", low) for w in CONDITION_WORDS)


def scaling_words(text: str) -> set[str]:
    low = normalize(text).lower()
    found = set()
    for word, canon in SCALING_WORDS.items():
        if re.search(rf"\b{re.escape(word)}\b", low):
            found.add(canon)
    return found


def direction(text: str) -> str | None:
    """Return 'up', 'down' or None for the change words in a sentence."""
    low = normalize(text).lower()
    up = any(re.search(rf"\b{re.escape(w)}\b", low) for w in UP_WORDS)
    down = any(re.search(rf"\b{re.escape(w)}\b", low) for w in DOWN_WORDS)
    if up and not down:
        return "up"
    if down and not up:
        return "down"
    return None


def numbers(text: str) -> list[tuple[float, str]]:
    """Numbers with an optional unit, as (value, unit) pairs. Skips [n] citations."""
    out: list[tuple[float, str]] = []
    cleaned = CITATION_MARKER.sub(" ", normalize(text))
    for match in NUMBER_RE.finditer(cleaned):
        unit = (match.group(2) or "").lower().rstrip("s")
        if unit == "%":
            unit = "%"
        out.append((float(match.group(1)), unit))
    return out


def number_context(text: str, value: float, unit: str, window: int = 3) -> set[str]:
    """Content words around a number, used to match two numbers about one thing."""
    norm = CITATION_MARKER.sub(" ", normalize(text))
    for match in NUMBER_RE.finditer(norm):
        unit_found = (match.group(2) or "").lower().rstrip("s")
        if unit_found == "%":
            unit_found = "%"
        if abs(float(match.group(1)) - value) > 1e-12 or unit_found != unit:
            continue
        before = norm[: match.start()].split()[-window:]
        after = norm[match.end():].split()[:window]
        return content_tokens(" ".join(before + after))
    return set()


def title_key(text: str) -> str:
    """Normalised title for matching references against the library."""
    low = normalize(text).lower()
    low = re.sub(r"[^a-z0-9 ]+", " ", low)
    return SPACE_RE.sub(" ", low).strip()
