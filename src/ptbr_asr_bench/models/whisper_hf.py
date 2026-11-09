"""Whisper (or any Hugging Face seq2seq ASR checkpoint) through the transformers pipeline.

fp16 on GPU, fp32 on CPU, batch size 1, no chunking (audio over 30 s is cut by the model).

Config keys:
  model_id        HF id, e.g. openai/whisper-large-v3
  language        e.g. "portuguese"; null detects it
  max_new_tokens  default 128
  num_beams       default 1 (greedy)
"""

from __future__ import annotations

import numpy as np

from .base import ASRModel


class WhisperHF(ASRModel):
    def __init__(self, name: str, cfg: dict):
        super().__init__(name, cfg)
        import torch
        from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor, pipeline

        self.torch = torch
        self.cuda = torch.cuda.is_available()
        dtype = torch.float16 if self.cuda else torch.float32
        model_id = cfg["model_id"]
        model = AutoModelForSpeechSeq2Seq.from_pretrained(model_id, dtype=dtype, low_cpu_mem_usage=True,
                                                          use_safetensors=True)
        model.to("cuda:0" if self.cuda else "cpu")
        proc = AutoProcessor.from_pretrained(model_id)
        self.pipe = pipeline("automatic-speech-recognition", model=model, tokenizer=proc.tokenizer,
                             feature_extractor=proc.feature_extractor,
                             max_new_tokens=int(cfg.get("max_new_tokens", 128)), dtype=dtype,
                             device="cuda:0" if self.cuda else "cpu")
        gen = {"num_beams": int(cfg.get("num_beams", 1))}
        if cfg.get("language"):
            gen.update(language=cfg["language"], task="transcribe")
        self.generate_kwargs = gen

    def _sync(self) -> None:
        if self.cuda:
            self.torch.cuda.synchronize()

    def transcribe(self, audio: np.ndarray, sr: int) -> str:
        out = self.pipe({"array": audio, "sampling_rate": sr}, generate_kwargs=self.generate_kwargs)
        return out["text"].strip()
