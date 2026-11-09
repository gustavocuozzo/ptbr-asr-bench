import pytest

from ptbr_asr_bench.normalize import (
    normalize,
    normalize_reference,
    prepare_cv,
    prepare_fleurs,
    prepare_lapsbm,
    prepare_mls,
    strip_tags,
)


@pytest.mark.parametrize("raw, expected", [
    ("Segunda feira, às 10h.", "segunda feira às dez h"),
    ("Tranqüilo: 32°C", "tranquilo trinta e dois graus celsius"),
    ("O I N S S pagou 5.000 reais", "o inss pagou cinco mil reais"),
    ("--Olá-- mundo!", "olá mundo"),
    ("Mande um email", "mande um e mail"),
    ("Disse-lhe que viria", "disse lhe que viria"),
])
def test_normalize(raw, expected):
    assert normalize(raw) == expected


def test_reference_tags_are_removed():
    assert strip_tags("<UNK> bom dia <UNK>") == "bom dia"
    assert normalize_reference("<UNK>") == ""
    assert normalize_reference("olá <UNK> mundo") == "olá mundo"


@pytest.mark.parametrize("prep, raw", [
    (prepare_lapsbm, "A técnica poderá ser aplicada na terça feira\n"),
    (prepare_fleurs, "o gabinete afirmou que 19 dos feridos eram agentes policiais"),
    (prepare_mls, "disse-lhe ele tornou-se o primeiro"),
    (prepare_cv, "Lembre-se: o e-mail chega na quinta feira."),
])
def test_on_references_normalize_only_splits_hyphens(prep, raw):
    ref = prep(raw)
    assert ref and normalize(ref) == " ".join(ref.replace("-", " ").split())


def test_hyphenation_is_not_an_error():
    # CV references split hyphens ("lembre se"), the others keep them ("disse-lhe")
    for a, b in [("disse-lhe", "disse lhe"), ("lembre se", "lembre-se"), ("e-mail", "email")]:
        assert normalize(a) == normalize(b)


def test_cv_splits_hyphens_but_keeps_compound_words():
    assert prepare_cv("Lembre-se do e-mail de segunda-feira") == "lembre se do e-mail de segunda-feira"


def test_idempotent():
    for s in ["O I N S S pagou 2,5% em 1º de maio", "guarda-chuva, 3g e g1", "Ünico—teste"]:
        assert normalize(normalize(s)) == normalize(s)
