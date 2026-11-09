"""Export results of a run under a public label, with nothing else attached.

Typical use: models are run from a separate, private working directory (with private
adapters and configs); this command copies only what may be published into the public
repository:

* public datasets: per-utterance hypotheses (id, hyp, time_s) + the references they use;
* private datasets (internal: true): never hypotheses, only the aggregated summary rows.

The exported metadata contains only the public label, a hardware label and a free-text
source. Model configs, paths and machine details stay behind.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from . import io

_SAFE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def _check_label(label: str, what: str) -> None:
    if not _SAFE.match(label):
        raise ValueError(f"{what} {label!r} must match {_SAFE.pattern} (it becomes a file name)")


def export_hypotheses(dataset: str, run: str, label: str, hardware: str, to: str,
                      source: str = "proprietary model") -> Path:
    _check_label(label, "label")
    _check_label(hardware, "hardware")
    src = io.hyp_path(dataset, run, internal=False)
    if io.hyp_path(dataset, run, internal=True).exists() and not src.exists():
        raise PermissionError(f"{dataset} is a private dataset: only aggregated tables can be exported "
                              "(use --summary-only)")
    if not src.exists():
        raise FileNotFoundError(src)

    target_root = Path(to)
    rows = [{"id": r["id"], "hyp": r["hyp"], "time_s": r["time_s"]} for r in io.read_jsonl(src)]
    out = target_root / "hypotheses" / dataset / f"{label}@{hardware}.jsonl"
    io.write_jsonl(out, rows)
    io.write_meta(out, {"model": label, "dataset": dataset, "hardware_tag": hardware, "source": source})

    # references for the exported ids (merged with what the target already has)
    ids = {r["id"] for r in rows}
    target_refs = target_root / "refs" / f"{dataset}.jsonl"
    existing = {r["id"]: r for r in io.read_jsonl(target_refs)} if target_refs.exists() else {}
    for r in io.read_jsonl(io.refs_path(dataset)):
        if r["id"] in ids:
            existing.setdefault(r["id"], r)
    io.write_jsonl(target_refs, existing.values())
    return out


def export_summary(dataset: str, run: str, label: str, hardware: str, to: str,
                   internal: bool) -> Path:
    """Copy only the aggregated rows (ALL and subsets) of one run, relabeled."""
    _check_label(label, "label")
    _check_label(hardware, "hardware")
    src = io.results_root(internal) / "tables" / f"{dataset}__summary.csv"
    if not src.exists():
        raise FileNotFoundError(f"no summary table for {dataset}; run `ptbr-bench score` first")
    s = pd.read_csv(src, keep_default_na=False)
    s = s[s["model"] == run].copy()
    if s.empty:
        raise ValueError(f"run {run!r} not found in {src}")
    s["model"] = f"{label}@{hardware}"
    s["hardware"] = hardware
    out = Path(to) / "tables" / f"{dataset}__summary_published.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        prev = pd.read_csv(out, keep_default_na=False)
        s = pd.concat([prev[prev["model"] != f"{label}@{hardware}"], s], ignore_index=True)
    s.to_csv(out, index=False, float_format="%.4f")
    return out
