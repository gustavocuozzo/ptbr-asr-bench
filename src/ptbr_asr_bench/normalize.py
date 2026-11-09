"""Text normalization.

Scoring: ``normalize`` is applied to the hypothesis and to the reference of every dataset
before WER/CER are computed. It is the most complete of the preparation chains (the one
used for FLEURS), plus a last step that turns hyphens into spaces:

    acronyms ('I N S S' -> 'INSS') -> degrees ('32°C' -> '32 graus celsius')
    -> number format ('5.000' -> '5000', '2,2' -> '2.2') -> numbers spelled out
    -> lowercase -> trema ('ü' -> 'u') -> compound words ('email' -> 'e-mail')
    -> punctuation and digits removed (letters, spaces and hyphens kept)
    -> stray hyphens removed -> hyphens become spaces -> whitespace collapsed

The hyphen step is there because the references disagree: Common Voice writes 'lembre se',
while FLEURS, MLS and LapsBM write 'disse-lhe'. With hyphens split on both sides, 'vê-lo'
and 'vê lo' score the same on every dataset. Apart from that step the references are
already written in this form, so on them the function only splits hyphens
(``tests/test_normalize.py`` checks it); its job is to bring every model's output to the
same convention. Before that, ``strip_tags`` removes annotation tags such as ``<UNK>``
(unintelligible speech) from references: words a model outputs there count as insertions.

``NORMALIZATION_VERSION`` is stored with the cached per-utterance scores; change it whenever
``normalize`` changes, so that ``ptbr-bench score`` recomputes them.

Preparation: the ``prepare_*`` chains reproduce how the reference of each dataset was
written from its original transcript. ``ptbr-bench prepare`` uses them.

The building blocks live in ``text_ptbr.py``, an unchanged copy of the functions used to
prepare the references.
"""

from __future__ import annotations

import re

from . import text_ptbr as t

# Letters (with Portuguese accents), whitespace and hyphen; digits are removed because
# numbers were spelled out before.
_PUNCT_RE = re.compile(r"[^a-zA-ZáéíóúâêôãõàçÁÉÍÓÚÂÊÔÃÕÀÇ\s-]")
# Same, but keeping \w (digits, underscore, other letters): MLS and Common Voice.
_PUNCT_W_RE = re.compile(r"[^\w\sáéíóúâêôãõàçÁÉÍÓÚÂÊÔÃÕÀÇ-]")
_TAG_RE = re.compile(r"<[A-Z_]+>")

NORMALIZATION_VERSION = "2"  # 1: FLEURS chain; 2: + hyphens become spaces


def normalize(text: str) -> str:
    """Scoring normalization (hypotheses and references)."""
    text = t.normalize_acronyms(text)
    text = t.normalize_pt_degrees(text)
    text = t.normalize_pt_number_format(text)
    text = t.normalize_numbers_pt(text)
    text = text.lower()
    text = t.normalize_trema(text)
    text = t.normalize_compound_words(text)
    text = _PUNCT_RE.sub(" ", text)
    text = t.normalize_hyphens(text)
    text = text.replace("-", " ")
    return t.normalize_whitespace(text)


def strip_tags(text: str) -> str:
    """Remove annotation tags such as <UNK> from a reference."""
    return t.normalize_whitespace(_TAG_RE.sub(" ", text))


def normalize_reference(text: str) -> str:
    return normalize(strip_tags(text))


# --- Preparation chains -------------------------------------------------------------------


def prepare_fleurs(text: str) -> str:
    """FLEURS: applied to the `transcription` column (already lowercase, no punctuation)."""
    return normalize(text)


def prepare_lapsbm(text: str) -> str:
    text = t.normalize_acronyms(text)
    text = text.lower().strip()
    text = t.normalize_trema(text)
    text = t.normalize_compound_words(text)
    text = _PUNCT_RE.sub(" ", text)
    text = t.normalize_hyphens(text)
    return t.normalize_whitespace(text)


def prepare_mls(text: str) -> str:
    text = t.normalize_acronyms(text)
    text = text.lower()
    text = t.normalize_trema(text)
    text = t.normalize_compound_words(text)
    text = _PUNCT_W_RE.sub(" ", text)
    text = t.normalize_hyphens(text)
    return t.normalize_whitespace(text)


# Foreign words found in the Portuguese Common Voice sentences.
_CV_FOREIGN_WORDS = {
    "tomaž": "tomaz",
    "nuša": "nusa",
    "perpètua": "perpétua",
    "sueños": "suenos",
}
_CV_FOREIGN_RE = re.compile(r"\b(" + "|".join(re.escape(w) for w in _CV_FOREIGN_WORDS) + r")\b")


def prepare_cv(text: str) -> str:
    """Common Voice: hyphens become spaces first; compound words get theirs back."""
    text = re.sub(r"[-]+", " ", text)
    text = t.normalize_acronyms(text)
    text = text.lower().replace('"', "").replace("\\", "")
    text = t.normalize_trema(text)
    text = _CV_FOREIGN_RE.sub(lambda m: _CV_FOREIGN_WORDS[m.group(0)], text)
    text = t.normalize_compound_words(text)
    text = _PUNCT_W_RE.sub(" ", text)
    text = t.normalize_hyphens(text)
    return t.normalize_whitespace(text)


PREPARE = {
    "fleurs": prepare_fleurs,
    "lapsbm": prepare_lapsbm,
    "mls": prepare_mls,
    "cv": prepare_cv,
}
