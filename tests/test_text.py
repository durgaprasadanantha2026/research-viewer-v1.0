from qcompare.text import (
    content_tokens,
    direction,
    normalize,
    number_context,
    numbers,
    scaling_words,
    split_sentences,
    stem,
    title_key,
)


def test_normalize_fixes_spaces_dashes_and_line_breaks():
    raw = "A\u00a0 large   gap\nand a dash \u2013 here"
    assert normalize(raw) == "A large gap and a dash - here"


def test_normalize_joins_hyphenated_line_break():
    assert "gradients" in normalize("the gradi-\nents vanish")


def test_split_keeps_et_al_and_figure_abbreviations():
    text = "Wood et al. [7] reported this. Fig. 2 shows the circuit."
    assert split_sentences(text) == [
        "Wood et al. [7] reported this.",
        "Fig. 2 shows the circuit.",
    ]


def test_split_keeps_decimals_and_initials():
    text = "The fidelity is 0.72 after 8 layers. J. Smith agrees."
    parts = split_sentences(text)
    assert parts[0] == "The fidelity is 0.72 after 8 layers."
    assert parts[1] == "J. Smith agrees."


def test_split_does_not_split_on_lowercase_continuation():
    assert split_sentences("See e.g. the note below.") == ["See e.g. the note below."]


def test_stem_matches_plurals_and_ing_forms():
    assert stem("gradients") == "gradient"
    assert stem("decays") == "decay"
    assert stem("training") == "train"
    assert stem("fidelity") == "fidelity"


def test_content_tokens_drop_stopwords_and_stem():
    tokens = content_tokens("The variance of parameter gradients")
    assert tokens == {"variance", "parameter", "gradient"}


def test_numbers_keep_units():
    pairs = numbers("The measured fidelity is 0.72 after 8 layers")
    assert (0.72, "") in pairs
    assert (8, "layer") in pairs


def test_scaling_words_are_canonical():
    assert scaling_words("decays exponentially with depth") == {"exponential"}
    assert scaling_words("grows linearly") == {"linear"}


def test_direction_detects_change_words():
    assert direction("gradient variance increases with depth") == "up"
    assert direction("gradient variance decreases with depth") == "down"
    assert direction("gradient variance is measured") is None


def test_number_context_finds_nearby_words():
    context = number_context("the measured fidelity is 0.72 after 8 layers", 0.72, "")
    assert "fidelity" in context


def test_title_key_is_stable():
    assert title_key("A Survey of Grover Search.") == "a survey of grover search"
