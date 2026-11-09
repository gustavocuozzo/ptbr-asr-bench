"""Load a model adapter from any installed package.

    my-model:
      type: plugin
      class: my_package.adapters:MyModel   # subclass of ptbr_asr_bench.models.ASRModel
      ...                                  # any other keys are passed to the class in cfg

This keeps proprietary adapters, configs and model details out of this repository.
"""

from __future__ import annotations

import importlib

from .base import ASRModel


def load_plugin(name: str, cfg: dict) -> ASRModel:
    target = cfg.get("class")
    if not target or ":" not in target:
        raise ValueError(f"plugin model {name!r} needs class: 'package.module:ClassName'")
    module_name, cls_name = target.split(":", 1)
    cls = getattr(importlib.import_module(module_name), cls_name)
    if not (isinstance(cls, type) and issubclass(cls, ASRModel)):
        raise TypeError(f"{target} is not a subclass of ptbr_asr_bench.models.ASRModel")
    return cls(name, cfg)
