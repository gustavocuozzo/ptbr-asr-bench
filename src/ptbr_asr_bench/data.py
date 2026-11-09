"""Test sets are JSONL manifests, one utterance per line:

    {"id": ..., "audio_filepath": ..., "text": ..., "duration": ...,
     "offset": 0.0, "subset": ..., "speaker": ..., "gender": ...}

`audio_filepath` may be relative to the manifest's folder. Without `offset` the whole file
is the utterance; with it, `offset` and `duration` (seconds) select a segment of a longer
recording. `ptbr-bench prepare` writes these manifests for the public test sets.

The loader yields dicts with id, subset, duration, gender, ref (the manifest text) and
audio (float32 mono, resampled to 16 kHz) with its rate in sr.
"""

from __future__ import annotations

import json
from math import gcd
from pathlib import Path
from typing import Iterator

import numpy as np

TARGET_SR = 16_000


def to_mono_16k(samples, sr: int) -> np.ndarray:
    x = np.asarray(samples, dtype=np.float32)
    if x.ndim > 1:  # (n, channels)
        x = x.mean(axis=1)
    if sr != TARGET_SR:
        from scipy.signal import resample_poly

        g = gcd(sr, TARGET_SR)
        x = resample_poly(x, TARGET_SR // g, sr // g).astype(np.float32)
    return x


def read_segment(path: str | Path, offset: float = 0.0, duration: float | None = None) -> tuple[np.ndarray, int]:
    import soundfile as sf

    with sf.SoundFile(str(path)) as f:
        sr = f.samplerate
        start = int(round(offset * sr))
        frames = -1 if duration is None else int(round(duration * sr))
        if start:
            f.seek(start)
        x = f.read(frames, dtype="float32", always_2d=False)
    return x, sr


def read_manifest(path: str | Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_manifest(path: str, limit: int | None = None) -> Iterator[dict]:
    base = Path(path).parent
    name = Path(path).parent.name or Path(path).stem
    for n, r in enumerate(read_manifest(path)):
        if limit and n >= limit:
            return
        ap = Path(r["audio_filepath"])
        ap = ap if ap.is_absolute() else base / ap
        dur = r.get("duration")
        if "offset" in r:  # segment of a longer recording
            audio, sr = read_segment(ap, float(r["offset"]), float(dur))
        else:  # whole file, read to the end so a rounded duration cannot cut it
            audio, sr = read_segment(ap)
        x = to_mono_16k(audio, sr)
        yield {
            "id": str(r["id"]),
            "subset": r.get("subset", name),
            "duration": float(dur) if dur else len(x) / TARGET_SR,
            "gender": r.get("gender", "") or "",
            "ref": r["text"],
            "audio": x,
            "sr": TARGET_SR,
        }


def load_dataset_from_config(cfg: dict, limit: int | None = None) -> Iterator[dict]:
    """`type: manifest` reads `path`. `type: plugin` calls `loader: package.module:function`
    with limit= and the other keys of the entry; it must yield the same dicts as
    load_manifest (audio float32 mono at 16 kHz)."""
    kind = cfg.get("type", "manifest")
    if kind == "manifest":
        return load_manifest(cfg["path"], limit=limit)
    if kind == "plugin":
        import importlib

        target = cfg.get("loader", "")
        if ":" not in target:
            raise ValueError("plugin dataset needs loader: 'package.module:function'")
        module_name, fn_name = target.split(":", 1)
        fn = getattr(importlib.import_module(module_name), fn_name)
        kwargs = {k: v for k, v in cfg.items() if k not in ("type", "loader", "internal", "description")}
        return fn(limit=limit, **kwargs)
    raise ValueError(f"unknown dataset type {kind!r} (use 'manifest' or 'plugin')")
