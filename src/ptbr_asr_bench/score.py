"""Score stored hypotheses against the references of one dataset.

Both sides go through normalize.py: references through `normalize_reference` (tags such as
<UNK> removed, then `normalize`), hypotheses through `normalize`. An utterance whose run
failed (time_s < 0) is scored as an empty hypothesis and counted in `failed`.

Outputs (under results/ or results/internal/):
  scores/<dataset>/<run>.csv     per-utterance scores (cached until the run or
                                 NORMALIZATION_VERSION changes)
  tables/<dataset>__summary.csv  one row per run and group: ALL, plus each subset when
                                 the dataset has more than one
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd
from tqdm.auto import tqdm

from . import io
from .metrics import aggregate, score_utterance
from .normalize import NORMALIZATION_VERSION, normalize, normalize_reference

log = logging.getLogger(__name__)

_SCORE_COLS = ["w_sub", "w_del", "w_ins", "w_ref", "c_err", "c_ref"]


def _cached(cache: Path | None, hyp_file: Path) -> pd.DataFrame | None:
    if cache is None or not cache.exists() or cache.stat().st_mtime < hyp_file.stat().st_mtime:
        return None
    df = pd.read_csv(cache, keep_default_na=False, dtype={"norm_version": str})
    if "norm_version" not in df or not (df["norm_version"] == NORMALIZATION_VERSION).all():
        return None
    return df


def score_run(refs: pd.DataFrame, hyp_file: Path, cache: Path | None = None) -> pd.DataFrame:
    cached = _cached(cache, hyp_file)
    if cached is not None:
        return cached
    hyps = pd.DataFrame(list(io.read_jsonl(hyp_file)))
    df = refs.merge(hyps, on="id", how="inner")
    if len(df) < len(refs):
        log.warning("%s covers %d/%d utterances", hyp_file.name, len(df), len(refs))
    rows = []
    for r, h, t in zip(df["ref"], df["hyp"], df["time_s"]):
        rn = normalize_reference(str(r))
        hn = "" if t < 0 else normalize(str(h))
        s = score_utterance(rn, hn)
        rows.append((rn, hn, s.w_sub, s.w_del, s.w_ins, s.w_ref, s.c_err, s.c_ref))
    sc = pd.DataFrame(rows, columns=["ref_norm", "hyp_norm", *_SCORE_COLS])
    out = pd.concat([df[["id", "subset", "duration", "time_s"]].reset_index(drop=True), sc], axis=1)
    out["norm_version"] = NORMALIZATION_VERSION
    if cache is not None:
        cache.parent.mkdir(parents=True, exist_ok=True)
        out.to_csv(cache, index=False)
    return out


def summarize(per_utt: pd.DataFrame, n_boot: int = 1000) -> pd.DataFrame:
    rows = [{"group": "ALL", **aggregate(per_utt, n_boot)}]
    if per_utt["subset"].nunique() > 1:
        for subset, g in per_utt.groupby("subset", sort=True):
            rows.append({"group": subset, **aggregate(g, n_boot)})
    return pd.DataFrame(rows)


def score(dataset: str, internal: bool = False, runs: list[str] | None = None,
          n_boot: int = 1000) -> pd.DataFrame:
    root = io.results_root(internal)
    refs = pd.DataFrame(list(io.read_jsonl(io.refs_path(dataset, internal)))).drop_duplicates("id")
    hyp_dir = root / "hypotheses" / dataset
    files = sorted(hyp_dir.glob("*.jsonl"))
    if runs:
        files = [p for p in files if p.stem in runs]
    if not files:
        raise FileNotFoundError(f"no hypotheses in {hyp_dir}")
    summaries = []
    for f in tqdm(files, desc=f"scoring {dataset}"):
        per_utt = score_run(refs, f, root / "scores" / dataset / f"{f.stem}.csv")
        s = summarize(per_utt, n_boot)
        s.insert(0, "dataset", dataset)
        s.insert(1, "model", f.stem)
        s.insert(2, "hardware", io.read_meta(f).get("hardware_tag", ""))
        summaries.append(s)
    summary = pd.concat(summaries, ignore_index=True)
    out = root / "tables" / f"{dataset}__summary.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    summary.to_csv(out, index=False, float_format="%.4f")
    return summary
