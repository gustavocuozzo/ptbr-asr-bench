from __future__ import annotations

import time
from abc import ABC, abstractmethod

import numpy as np


class ASRModel(ABC):
    """Minimal interface: one utterance in, text out. Audio is float32 mono 16 kHz."""

    def __init__(self, name: str, cfg: dict):
        self.name = name
        self.cfg = cfg

    @abstractmethod
    def transcribe(self, audio: np.ndarray, sr: int) -> str: ...

    def _sync(self) -> None:
        """Override for async devices (CUDA) so timings include all queued work."""

    def timed_transcribe(self, audio: np.ndarray, sr: int) -> tuple[str, float]:
        self._sync()
        t0 = time.perf_counter()
        text = self.transcribe(audio, sr)
        self._sync()
        return text, time.perf_counter() - t0

    def warmup(self, n: int = 3) -> None:
        x = (np.random.default_rng(0).standard_normal(16_000 * 3) * 0.01).astype(np.float32)
        for _ in range(n):
            self.transcribe(x, 16_000)
