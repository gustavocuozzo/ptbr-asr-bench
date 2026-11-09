"""End to end with tiny audio files: plugin loading, segment reading, run bookkeeping,
scoring, report and export guarantees."""

import json
import sys
import textwrap

import numpy as np
import pytest
import soundfile as sf

from ptbr_asr_bench import io
from ptbr_asr_bench.data import load_manifest
from ptbr_asr_bench.export import export_hypotheses, export_summary
from ptbr_asr_bench.models import build_model


@pytest.fixture
def workdir(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    pkg = tmp_path / "fakepkg"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("")
    (pkg / "adapter.py").write_text(textwrap.dedent("""
        from ptbr_asr_bench.models import ASRModel
        class Echo(ASRModel):
            def transcribe(self, audio, sr):
                if self.cfg.get("fail_short") and len(audio) < 16000:
                    raise RuntimeError("too short")
                return self.cfg.get("text", "olá mundo")
    """))
    monkeypatch.syspath_prepend(str(tmp_path))
    yield tmp_path
    sys.modules.pop("fakepkg.adapter", None)
    sys.modules.pop("fakepkg", None)


def test_plugin_loading(workdir):
    m = build_model("x", {"type": "plugin", "class": "fakepkg.adapter:Echo", "text": "oi"})
    text, secs = m.timed_transcribe(np.zeros(1600, dtype=np.float32), 16000)
    assert text == "oi" and secs >= 0
    with pytest.raises(TypeError):
        build_model("y", {"type": "plugin", "class": "json:dumps"})


def test_manifest_reads_whole_files_and_segments(tmp_path):
    sr = 8000
    x = np.arange(4 * sr, dtype=np.float32) / (4 * sr)  # ramp 0..1 over 4 s
    sf.write(tmp_path / "long.wav", x, sr, subtype="FLOAT")
    sf.write(tmp_path / "short.wav", x[:sr], sr, subtype="FLOAT")
    rows = [{"id": "seg", "audio_filepath": "long.wav", "offset": 1.0, "duration": 2.0, "text": "a"},
            {"id": "whole", "audio_filepath": "short.wav", "duration": 0.9, "text": "b"}]
    (tmp_path / "test.jsonl").write_text("\n".join(json.dumps(r) for r in rows))
    seg, whole = list(load_manifest(str(tmp_path / "test.jsonl")))
    assert seg["sr"] == 16000 and len(seg["audio"]) == 2 * 16000
    assert abs(float(seg["audio"][16000]) - 0.5) < 0.01  # middle of the segment = 2 s into the file
    assert len(whole["audio"]) == 16000 and whole["duration"] == 0.9  # read to the end anyway


def _write_dataset(root, n=3):
    sr = 16000
    rows = []
    for i in range(n):
        sf.write(root / f"u{i}.wav", np.zeros(sr * (i + 1) // 2, dtype=np.float32), sr)
        rows.append({"id": f"u{i}", "audio_filepath": f"u{i}.wav", "duration": (i + 1) / 2,
                     "text": "olá <UNK> mundo" if i == 0 else "olá mundo"})
    (root / "test.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows))


def test_run_score_report(workdir):
    from ptbr_asr_bench.report import overview
    from ptbr_asr_bench.run import run
    from ptbr_asr_bench.score import score

    (workdir / "d").mkdir()
    _write_dataset(workdir / "d")
    (workdir / "models.yaml").write_text(
        "echo:\n  type: plugin\n  class: fakepkg.adapter:Echo\n  text: 'Olá, mundo!'\n  fail_short: true\n")
    (workdir / "datasets.yaml").write_text("toy:\n  type: manifest\n  path: d/test.jsonl\n")
    run("echo", "toy", "models.yaml", "datasets.yaml", warmup=0, hardware_tag="cpu")
    hyps = list(io.read_jsonl(io.hyp_path("toy", "echo@cpu")))
    assert [h["hyp"] for h in hyps] == ["error", "Olá, mundo!", "Olá, mundo!"]  # u0 is 0.5 s
    s = score("toy", n_boot=10).set_index("group").loc["ALL"]
    # u0 failed -> empty hypothesis, 2 deletions (the <UNK> tag is not a reference word)
    assert s["failed"] == 1 and s["n"] == 3
    assert s["del"] == pytest.approx(100 * 2 / 6) and s["wer"] == pytest.approx(100 * 2 / 6)
    md = overview().read_text()
    assert "toy" in md and "echo@cpu" in md


def _fake_run(dataset, run, internal=False):
    io.write_jsonl(io.refs_path(dataset, internal), [
        {"id": "u1", "subset": "s", "duration": 2.0, "gender": "", "ref": "olá mundo"},
        {"id": "u2", "subset": "s", "duration": 1.0, "gender": "", "ref": "tudo bem"}])
    p = io.hyp_path(dataset, run, internal)
    io.write_jsonl(p, [{"id": "u1", "hyp": "olá mundo", "time_s": 0.1},
                       {"id": "u2", "hyp": "tudo bom", "time_s": 0.05}])
    io.write_meta(p, {"model": run, "model_config": {"encoder": "/secret/path/model.onnx", "arch": "secret"},
                      "hardware": {"platform": "secret-host"}})


def test_export_strips_private_metadata(workdir):
    _fake_run("pub", "my-model@gpu0")
    out = export_hypotheses("pub", "my-model@gpu0", "model-a", "a10", str(workdir / "public"))
    exported = (workdir / "public").rglob("*")
    blob = " ".join(p.read_text() for p in exported if p.is_file())
    assert "secret" not in blob and "my-model" not in blob
    assert out.name == "model-a@a10.jsonl"
    meta = json.loads(out.with_suffix(".meta.json").read_text())
    assert set(meta) == {"model", "dataset", "hardware_tag", "source"}


def test_score_cache_from_another_normalization_is_recomputed(workdir):
    import pandas as pd

    from ptbr_asr_bench.score import score

    _fake_run("pub", "m@cpu")
    wer = score("pub", n_boot=10).set_index("group").loc["ALL", "wer"]
    assert wer == pytest.approx(25.0)
    cache = workdir / "results/scores/pub/m@cpu.csv"
    stale = pd.read_csv(cache, keep_default_na=False)
    stale["w_sub"] = 0  # as if an older normalization had matched "bom" and "bem"
    stale["norm_version"] = "old"
    stale.to_csv(cache, index=False)  # newer than the hypotheses, as a real cache would be
    assert score("pub", n_boot=10).set_index("group").loc["ALL", "wer"] == pytest.approx(25.0)


def test_internal_dataset_hypotheses_cannot_be_exported(workdir):
    from ptbr_asr_bench.score import score

    _fake_run("priv", "my-model@gpu0", internal=True)
    with pytest.raises(PermissionError):
        export_hypotheses("priv", "my-model@gpu0", "model-a", "a10", str(workdir / "public"))
    score("priv", internal=True, n_boot=10)
    path = export_summary("priv", "my-model@gpu0", "model-a", "a10", str(workdir / "public"), internal=True)
    text = path.read_text()
    assert "model-a@a10" in text and "my-model" not in text
    assert not list((workdir / "public").rglob("*.jsonl"))


def test_label_must_be_a_safe_file_name(workdir):
    _fake_run("pub", "r")
    with pytest.raises(ValueError):
        export_hypotheses("pub", "r", "../escape", "a10", str(workdir / "public"))


def test_plugin_dataset(workdir):
    from ptbr_asr_bench.data import load_dataset_from_config

    (workdir / "fakepkg" / "loader.py").write_text(textwrap.dedent("""
        import numpy as np
        def load(limit=None, n=5):
            for i in range(min(n, limit or n)):
                yield {"id": f"x{i}", "subset": "s", "duration": 1.0, "gender": "", "ref": "a",
                       "audio": np.zeros(16000, dtype="float32"), "sr": 16000}
    """))
    rows = list(load_dataset_from_config({"type": "plugin", "loader": "fakepkg.loader:load", "n": 4,
                                          "internal": True}, limit=2))
    assert [r["id"] for r in rows] == ["x0", "x1"]
    sys.modules.pop("fakepkg.loader", None)


def test_config_expands_environment_variables(tmp_path, monkeypatch):
    from ptbr_asr_bench.config import load_configs

    monkeypatch.setenv("MODELS_DIR", "/models")
    (tmp_path / "m.yaml").write_text("m:\n  type: plugin\n  path: ${MODELS_DIR}/a.onnx\n")
    (tmp_path / "d.yaml").write_text("d:\n  path: data/d/test.jsonl\n")
    mcfg, _ = load_configs(str(tmp_path / "m.yaml"), str(tmp_path / "d.yaml"), "m", "d")
    assert mcfg["path"] == "/models/a.onnx"
