"""YAML configs. Environment variables (${VAR}) are expanded before parsing, so model and
data paths can point to a container's mount points."""

from __future__ import annotations

import os
from pathlib import Path

import yaml


def load_yaml(path: str) -> dict:
    return yaml.safe_load(os.path.expandvars(Path(path).read_text(encoding="utf-8"))) or {}


def load_configs(models_cfg: str, datasets_cfg: str, model: str, dataset: str) -> tuple[dict, dict]:
    models, datasets = load_yaml(models_cfg), load_yaml(datasets_cfg)
    if model not in models:
        raise KeyError(f"model {model!r} not in {models_cfg}; available: {sorted(models)}")
    if dataset not in datasets:
        raise KeyError(f"dataset {dataset!r} not in {datasets_cfg}; available: {sorted(datasets)}")
    return models[model], datasets[dataset]


def dataset_is_internal(datasets_cfg: str, dataset: str) -> bool:
    return bool(load_yaml(datasets_cfg).get(dataset, {}).get("internal", False))
