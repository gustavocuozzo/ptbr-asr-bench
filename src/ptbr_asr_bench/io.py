"""On-disk formats.

results/
  refs/<dataset>.jsonl                 one line per utterance: id, subset, duration, gender, ref
  hypotheses/<dataset>/<model>.jsonl   one line per utterance: id, hyp, time_s
  hypotheses/<dataset>/<model>.meta.json  model config, hardware tag and machine info

Internal (non-public) datasets are written under results/internal/ instead, which is
git-ignored. Only aggregated tables from there should ever be copied out.
"""

from __future__ import annotations

import json
import os
import platform
from pathlib import Path
from typing import Iterable, Iterator

RESULTS = Path("results")


def results_root(internal: bool) -> Path:
    return RESULTS / "internal" if internal else RESULTS


def refs_path(dataset: str, internal: bool = False) -> Path:
    return results_root(internal) / "refs" / f"{dataset}.jsonl"


def hyp_path(dataset: str, model: str, internal: bool = False) -> Path:
    return results_root(internal) / "hypotheses" / dataset / f"{model}.jsonl"


def write_jsonl(path: Path, rows: Iterable[dict], append: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a" if append else "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def read_jsonl(path: Path) -> Iterator[dict]:
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def done_ids(path: Path) -> set[str]:
    return {r["id"] for r in read_jsonl(path)} if path.exists() else set()


def _cpu_model() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return ""


def hardware_info() -> dict:
    info = {"platform": platform.platform(), "processor": platform.processor() or platform.machine(),
            "cpu_model": _cpu_model(), "cpu_count": os.cpu_count(),
            "cpus_available": len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None}
    try:
        import torch
        if torch.cuda.is_available():
            info["gpu"] = torch.cuda.get_device_name(0)
    except ImportError:
        pass
    return info


def write_meta(path: Path, meta: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.with_suffix(".meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")


def read_meta(path: Path) -> dict:
    p = path.with_suffix(".meta.json")
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
