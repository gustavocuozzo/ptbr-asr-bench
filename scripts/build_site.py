#!/usr/bin/env python3
"""Build the results page: docs/index.html (one self-contained file) + docs/data/*.csv.

Inputs (all already public):
  results/tables/<dataset>__summary.csv            public test sets (ptbr-bench score)
  results/tables/<dataset>__summary_published.csv  private sets, aggregated rows (export)
  site/site.yaml, site/template.html, site/style.css, site/page.js

Usage: python scripts/build_site.py [--out docs]
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import sys
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "results" / "tables"
NUM = ("n", "failed", "hours", "wer", "wer_ci_lo", "wer_ci_hi", "sub", "del", "ins", "cer", "rtf")
METRICS = ("wer", "wer_ci_lo", "wer_ci_hi", "sub", "del", "ins", "cer")


def read_summary(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k in NUM:
            try:
                r[k] = float(r[k]) if r.get(k, "") != "" else None
            except ValueError:
                r[k] = None
    return rows


def r2(x, nd=2):
    return None if x is None else round(x, nd)


def summary_path(ds: str) -> Path | None:
    for name in (f"{ds}__summary.csv", f"{ds}__summary_published.csv"):
        if (TABLES / name).exists():
            return TABLES / name
    return None


def build_data(cfg: dict) -> dict:
    models: dict[str, dict] = {}
    results: dict[str, dict] = {}      # dataset -> model -> metrics
    datasets = []
    for ds, meta in cfg["datasets"].items():
        path = summary_path(ds)
        if path is None:
            continue
        rows = [r for r in read_summary(path) if r["group"] == "ALL" and r["hardware"] != "smoke"]
        if not rows:
            continue
        per = results.setdefault(ds, {})
        for r in rows:
            label, _, hw = r["model"].partition("@")
            m = cfg["models"].get(label, {})
            models.setdefault(label, {"id": label, "name": m.get("name", label), "group": m.get("group", "cpqd"),
                                      "hardware": hw})
            if label in per:
                sys.exit(f"{ds}: {label} has more than one run ({per[label]['run']}, {r['model']}); keep one")
            per[label] = {**{k: r2(r[k]) for k in METRICS}, "rtf": r2(r["rtf"], 4), "hardware": hw,
                          "run": r["model"], "failed": int(r["failed"] or 0)}
        datasets.append({"id": ds, "name": meta.get("name", ds), "style": meta.get("style", ""),
                         "rate": meta.get("rate", ""), "private": bool(meta.get("private", False)),
                         "n": int(rows[0]["n"]), "hours": r2(rows[0]["hours"])})
    hw_names = {h: cfg.get("hardware", {}).get(h, h) for h in {m["hardware"] for m in models.values()}}
    return {
        "built": date.today().isoformat(),
        "groups": cfg["groups"],
        "models": list(models.values()),
        "datasets": datasets,
        "results": results,
        "hardware_names": hw_names,
        "callcenter_description": cfg.get("callcenter_description", ""),
    }


def write_csvs(data: dict, out: Path) -> list[str]:
    out.mkdir(parents=True, exist_ok=True)
    names = {m["id"]: m for m in data["models"]}
    p = out / "results.csv"
    with p.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["dataset", "private", "model", "group", "hardware", "n", "hours",
                    "wer", "wer_ci_lo", "wer_ci_hi", "sub", "del", "ins", "cer", "rtf"])
        for d in data["datasets"]:
            for mid, v in data["results"][d["id"]].items():
                w.writerow([d["id"], d["private"], names[mid]["name"], names[mid]["group"], v["hardware"], d["n"], d["hours"]]
                           + [v[k] for k in METRICS] + [v["rtf"]])
    return [p.name]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs"))
    a = ap.parse_args()
    cfg = yaml.safe_load((ROOT / "site" / "site.yaml").read_text(encoding="utf-8"))
    data = build_data(cfg)
    if not data["results"]:
        sys.exit("no results in results/tables/ - run ptbr-bench score first")

    out = Path(a.out)
    files = write_csvs(data, out / "data")
    tpl = (ROOT / "site" / "template.html").read_text(encoding="utf-8")
    css = (ROOT / "site" / "style.css").read_text(encoding="utf-8")
    js = (ROOT / "site" / "page.js").read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    page = (tpl.replace("{{CSS}}", css).replace("{{JS}}", js).replace("{{DATA}}", payload)
            .replace("{{TITLE}}", html.escape(cfg["title"])).replace("{{SUBTITLE}}", html.escape(cfg["subtitle"]))
            .replace("{{AUTHORS}}", cfg["authors"]).replace("{{REPO}}", cfg["repo_url"])
            .replace("{{TLDR}}", cfg.get("tldr") or "").replace("{{BUILT}}", data["built"]))
    (out / "index.html").write_text(page, encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    print(f"wrote {out / 'index.html'} ({len(data['models'])} models, {len(data['datasets'])} test sets) "
          f"+ data/{', data/'.join(files)}")


if __name__ == "__main__":
    main()
