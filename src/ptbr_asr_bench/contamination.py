"""Train/test contamination checks.

1. clips: Common Voice clip names (common_voice_pt_<n>.mp3) are stable across releases,
   but each release re-draws train/dev/test. This compares the clips of the official
   test.tsv of a release with the audio paths of your training manifest(s).
2. text: exact match of normalized reference sentences of a test set against your training
   transcripts. Sentence reuse is common in Common Voice and MLS, so a text match is a
   warning sign, not proof of audio overlap.
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

from . import io
from .normalize import normalize, normalize_reference

_CV = re.compile(r"common_voice_pt_\d+")


def _iter_manifest_paths(path: Path):
    with path.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                r = json.loads(line) if line.lstrip().startswith("{") else {"audio_filepath": line.strip()}
                yield r.get("audio_filepath") or r.get("path") or r.get("audio") or ""


def check_cv_clips(cv_test_tsv: str, train_manifests: list[str]) -> dict:
    with open(cv_test_tsv, encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    test = {_CV.search(r["path"]).group(0): r for r in rows if _CV.search(r["path"])}
    test_speakers = {r["client_id"] for r in rows}
    train = set()
    for m in train_manifests:
        for p in _iter_manifest_paths(Path(m)):
            mm = _CV.search(str(p))
            if mm:
                train.add(mm.group(0))
    overlap = sorted(set(test) & train)
    return {"cv_test_clips": len(test), "cv_test_speakers": len(test_speakers),
            "train_cv_clips": len(train), "overlapping_clips": len(overlap),
            "overlap_ratio": len(overlap) / max(len(test), 1),
            "overlapping_speakers": len({test[c]["client_id"] for c in overlap}),
            "examples": overlap[:20]}


def check_text_overlap(dataset: str, train_texts: list[str], subset: str | None = None,
                       min_words: int = 4, internal: bool = False) -> dict:
    train = set()
    for t in train_texts:
        with open(t, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("{"):
                    line = json.loads(line).get("text", "")
                n = normalize(line)
                if len(n.split()) >= min_words:
                    train.add(n)
    refs = [r for r in io.read_jsonl(io.refs_path(dataset, internal)) if subset is None or r["subset"] == subset]
    cand = [(r, normalize_reference(r["ref"])) for r in refs]
    cand = [(r, n) for r, n in cand if len(n.split()) >= min_words]
    hits = [r for r, n in cand if n in train]
    by_subset: dict[str, int] = {}
    for r in hits:
        by_subset[r["subset"]] = by_subset.get(r["subset"], 0) + 1
    return {"checked_sentences": len(cand), "matching_sentences": len(hits),
            "ratio": len(hits) / max(len(cand), 1), "by_subset": by_subset,
            "examples": [r["ref"] for r in hits[:10]], "min_words": min_words}
