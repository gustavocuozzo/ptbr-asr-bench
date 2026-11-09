from __future__ import annotations

from .base import ASRModel


def build_model(name: str, cfg: dict) -> ASRModel:
    kind = cfg["type"]
    if kind == "faster_whisper":
        from .faster_whisper import FasterWhisper

        return FasterWhisper(name, cfg)
    if kind == "whisper_hf":
        from .whisper_hf import WhisperHF

        return WhisperHF(name, cfg)
    if kind == "plugin":
        from .plugin import load_plugin

        return load_plugin(name, cfg)
    raise ValueError(f"unknown model type {kind!r} (use 'faster_whisper', 'whisper_hf' or 'plugin')")


__all__ = ["ASRModel", "build_model"]
