"""Overview tables across datasets: one row per run (<model>@<hardware>), one column per
dataset, from every tables/<dataset>__summary.csv and, for datasets whose utterances are
not published, tables/<dataset>__summary_published.csv (aggregated rows only).

Writes tables/overview.csv (long format) and tables/overview.md (WER, deletions, insertions
and RTF). With internal=True the overview goes to results/internal/tables/ and covers the
public tables too.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from . import io

DATASET_ORDER = ["lapsbm", "fleurs", "mls", "cv"]

TABLES = {
    "wer": ("WER (%)", "{:.2f}"),
    "del": ("Deletions (% of reference words)", "{:.2f}"),
    "ins": ("Insertions (% of reference words)", "{:.2f}"),
    "rtf": ("RTF (processing time / audio duration)", "{:.3f}"),
}


def _read(tables_dir: Path) -> pd.DataFrame:
    parts = []
    for p in sorted(tables_dir.glob("*__summary*.csv")):
        if p.name == "overview.csv":
            continue
        s = pd.read_csv(p, keep_default_na=False)
        if "dataset" not in s.columns:
            s.insert(0, "dataset", p.name.split("__", 1)[0])
        parts.append(s)
    if not parts:
        raise FileNotFoundError(f"no summary tables in {tables_dir}; run `ptbr-bench score` first")
    df = pd.concat(parts, ignore_index=True)
    return df[df["group"] == "ALL"].drop_duplicates(["dataset", "model"], keep="last")


def _order(datasets) -> list[str]:
    known = [d for d in DATASET_ORDER if d in set(datasets)]
    return known + sorted(set(datasets) - set(known))


def overview(internal: bool = False) -> Path:
    tables_dir = io.results_root(internal) / "tables"
    sources = [io.results_root(False) / "tables", tables_dir] if internal else [tables_dir]
    parts = [_read(d) for d in sources if d.is_dir() and any(d.glob("*__summary*.csv"))]
    if not parts:
        raise FileNotFoundError(f"no summary tables in {sources}; run `ptbr-bench score` first")
    df = pd.concat(parts, ignore_index=True).drop_duplicates(["dataset", "model"], keep="last")
    tables_dir.mkdir(parents=True, exist_ok=True)
    cols = _order(df["dataset"].unique())
    df.to_csv(tables_dir / "overview.csv", index=False, float_format="%.4f")
    md = []
    for metric, (title, fmt) in TABLES.items():
        pv = df.pivot(index="model", columns="dataset", values=metric)[cols]
        pv = pv.apply(pd.to_numeric, errors="coerce").sort_index()
        md.append(f"### {title}\n")
        md.append(pv.map(lambda v: "" if pd.isna(v) else fmt.format(v)).to_markdown())
        md.append("")
    hours = df.groupby("dataset")[["n", "hours"]].max().reindex(cols)
    md.append("### Test sets\n")
    md.append(hours.assign(hours=hours["hours"].map("{:.2f}".format)).to_markdown())
    out = tables_dir / "overview.md"
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    return out
