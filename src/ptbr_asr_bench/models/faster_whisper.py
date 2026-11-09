"""Whisper through faster-whisper (CTranslate2).

Config keys (all but `model` optional):
  model                        size name (small, medium, large-v3, turbo...) or local path
  device                       cpu (default) or cuda
  compute_type                 default "default" (CTranslate2 picks per device)
  cpu_threads                  default 0 (CTranslate2 default)
  language                     default "pt"; null detects it
  beam_size                    default 5 (faster-whisper's default)
  vad_filter                   default false
  condition_on_previous_text   default true
  without_timestamps           default true
Any other key under `transcribe_options` is passed to WhisperModel.transcribe.
"""

from __future__ import annotations

import numpy as np

from .base import ASRModel


class FasterWhisper(ASRModel):
    def __init__(self, name: str, cfg: dict):
        super().__init__(name, cfg)
        from faster_whisper import WhisperModel

        self.model = WhisperModel(
            cfg["model"],
            device=cfg.get("device", "cpu"),
            compute_type=cfg.get("compute_type", "default"),
            cpu_threads=int(cfg.get("cpu_threads", 0)),
            num_workers=1,
        )
        self.options = {
            "language": cfg.get("language", "pt"),
            "beam_size": int(cfg.get("beam_size", 5)),
            "vad_filter": bool(cfg.get("vad_filter", False)),
            "condition_on_previous_text": bool(cfg.get("condition_on_previous_text", True)),
            "without_timestamps": bool(cfg.get("without_timestamps", True)),
            **(cfg.get("transcribe_options") or {}),
        }

    def transcribe(self, audio: np.ndarray, sr: int) -> str:
        if sr != 16_000:
            raise ValueError("faster-whisper expects 16 kHz audio")
        segments, _ = self.model.transcribe(audio, **self.options)
        # segments is a generator: decoding happens here, inside the timed call
        return " ".join(s.text.strip() for s in segments).strip()
