"""WER, CER and RTF.

* WER is the corpus WER: total word edits (substitutions + deletions + insertions) over
  total reference words, with a bootstrap 95% interval that resamples utterances. The
  three edit types are also reported separately, as % of reference words.
* CER is the same at character level (spaces included).
* RTF is total processing time over total audio duration. Utterances that failed
  (time_s < 0) are left out of RTF and counted in `failed`.

Text must already be normalized (normalize.py); here it is only split on whitespace.
"""

from __future__ import annotations

from dataclasses import dataclass

import jiwer
import numpy as np
import pandas as pd


@dataclass(frozen=True)
class UttScore:
    w_sub: int
    w_del: int
    w_ins: int
    w_ref: int
    c_err: int
    c_ref: int

    @property
    def w_err(self) -> int:
        return self.w_sub + self.w_del + self.w_ins


def _word_edits(ref: str, hyp: str) -> tuple[int, int, int, int]:
    r, h = ref.split(), hyp.split()
    if not r:
        return 0, 0, len(h), 0
    if not h:
        return 0, len(r), 0, len(r)
    o = jiwer.process_words(" ".join(r), " ".join(h))
    return o.substitutions, o.deletions, o.insertions, len(r)


def _char_edits(ref: str, hyp: str) -> tuple[int, int]:
    r, h = " ".join(ref.split()), " ".join(hyp.split())
    if not r:
        return len(h), 0
    if not h:
        return len(r), len(r)
    o = jiwer.process_characters(r, h)
    return o.substitutions + o.deletions + o.insertions, len(r)


def score_utterance(ref_norm: str, hyp_norm: str) -> UttScore:
    s, d, i, n = _word_edits(ref_norm, hyp_norm)
    ce, cn = _char_edits(ref_norm, hyp_norm)
    return UttScore(s, d, i, n, ce, cn)


def bootstrap_ci(err: np.ndarray, ref: np.ndarray, n_boot: int = 1000, seed: int = 0,
                 alpha: float = 0.05) -> tuple[float, float]:
    """Percentile bootstrap CI of a corpus error rate, resampling utterances."""
    if len(err) == 0 or ref.sum() == 0:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(err), size=(n_boot, len(err)))
    rates = err[idx].sum(axis=1) / np.maximum(ref[idx].sum(axis=1), 1)
    lo, hi = np.quantile(rates, [alpha / 2, 1 - alpha / 2])
    return float(lo), float(hi)


def aggregate(df: pd.DataFrame, n_boot: int = 1000) -> dict:
    """Summary metrics (%) of a per-utterance frame (one model, one group)."""
    ok = df["time_s"] >= 0
    w_err = (df["w_sub"] + df["w_del"] + df["w_ins"]).to_numpy()
    w_ref = df["w_ref"].to_numpy()
    nref = max(int(w_ref.sum()), 1)
    lo, hi = bootstrap_ci(w_err, w_ref, n_boot=n_boot)
    return {
        "n": len(df),
        "failed": int((~ok).sum()),
        "hours": df["duration"].sum() / 3600,
        "wer": 100 * w_err.sum() / nref,
        "wer_ci_lo": 100 * lo,
        "wer_ci_hi": 100 * hi,
        "sub": 100 * df["w_sub"].sum() / nref,
        "del": 100 * df["w_del"].sum() / nref,
        "ins": 100 * df["w_ins"].sum() / nref,
        "cer": 100 * df["c_err"].sum() / max(int(df["c_ref"].sum()), 1),
        "rtf": df.loc[ok, "time_s"].sum() / df.loc[ok, "duration"].sum() if ok.any() else float("nan"),
    }
