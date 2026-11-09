"""Run a model over a dataset and store raw hypotheses and per-utterance timing.

Resumable: utterances already in the output file are skipped, including failed ones
(hyp "error", time_s -1); delete those lines to retry them.
Timing covers only the model's transcribe() call: audio loading and resampling are left out.
"""

from __future__ import annotations

import logging

from tqdm.auto import tqdm

from . import io
from .config import load_configs
from .data import load_dataset_from_config
from .models import build_model

log = logging.getLogger(__name__)


def run(model_name: str, dataset_name: str, models_cfg: str, datasets_cfg: str,
        limit: int | None = None, warmup: int = 3, hardware_tag: str | None = None) -> None:
    mcfg, dcfg = load_configs(models_cfg, datasets_cfg, model_name, dataset_name)
    internal = bool(dcfg.get("internal", False))

    run_name = f"{model_name}@{hardware_tag}" if hardware_tag else model_name
    out = io.hyp_path(dataset_name, run_name, internal)
    refs = io.refs_path(dataset_name, internal)
    done = io.done_ids(out)
    known_refs = io.done_ids(refs)
    log.info("output: %s (%d already done)", out, len(done))

    model = build_model(model_name, mcfg)
    if warmup:
        model.warmup(warmup)

    meta = {"model": model_name, "model_config": mcfg, "dataset": dataset_name,
            "hardware": io.hardware_info(), "hardware_tag": hardware_tag or "",
            "source": "ptbr-asr-bench run"}
    io.write_meta(out, meta)

    for ex in tqdm(load_dataset_from_config(dcfg, limit=limit), desc=run_name):
        if ex["id"] not in known_refs:
            io.write_jsonl(refs, [{k: ex[k] for k in ("id", "subset", "duration", "gender", "ref")}], append=True)
            known_refs.add(ex["id"])
        if ex["id"] in done:
            continue
        try:
            text, secs = model.timed_transcribe(ex["audio"], ex["sr"])
        except Exception as e:  # keep going; the row is marked as failed
            log.warning("error on %s: %s", ex["id"], e)
            text, secs = "error", -1.0
        io.write_jsonl(out, [{"id": ex["id"], "hyp": text, "time_s": round(secs, 6)}], append=True)
