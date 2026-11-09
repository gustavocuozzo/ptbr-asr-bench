"""Preparation from the original layouts, without network access."""

import io as _io
import tarfile

import numpy as np
import pytest
import soundfile as sf

from ptbr_asr_bench.prepare import _extract, cv_rows, fleurs_rows, lapsbm_rows, mls_rows


def _wav(path, seconds=0.5, sr=16000):
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, np.zeros(int(seconds * sr), dtype=np.float32), sr)


def test_lapsbm(tmp_path):
    root = tmp_path / "lapsbm" / "audio"
    _wav(root / "LapsBM-F035" / "LapsBM_0700.wav", 1.0, 22050)
    (root / "LapsBM-F035" / "LapsBM_0700.txt").write_text("A Técnica  poderá\n", encoding="utf-8")
    (r,) = lapsbm_rows(root)
    assert r["id"] == "f035-0700" and r["text"] == "a técnica poderá"
    assert r["audio_filepath"] == "audio/LapsBM-F035/LapsBM_0700.wav" and r["duration"] == pytest.approx(1.0)


def test_fleurs(tmp_path):
    d = tmp_path / "fleurs"
    _wav(d / "audio" / "123.wav")
    d.joinpath("test.tsv").write_text(
        "1860\t123.wav\tTinha 20 anos.\ttinha 20 anos\tt i n h a |\t8000\tMALE\n", encoding="utf-8")
    (r,) = fleurs_rows(d / "test.tsv", d / "audio")
    assert r["id"] == "fleurs_pt_br_123" and r["text"] == "tinha vinte anos"
    assert r["raw_text"] == "Tinha 20 anos." and r["audio_filepath"] == "audio/123.wav"


def test_mls(tmp_path):
    t = tmp_path / "mls" / "test"
    _wav(t / "audio" / "7925" / "6390" / "7925_6390_000013.flac")
    (t / "transcripts.txt").write_text("7925_6390_000013\tdisse-lhe ele\n", encoding="utf-8")
    (r,) = mls_rows(t)
    assert r["id"] == "mls_pt_7925_6390_000013" and r["text"] == "disse-lhe ele"
    assert r["audio_filepath"] == "test/audio/7925/6390/7925_6390_000013.flac"


def test_cv(tmp_path):
    d = tmp_path / "pt"
    _wav(d / "clips" / "common_voice_pt_1.wav")
    (d / "test.tsv").write_text(
        "client_id\tpath\tsentence_id\tsentence\tgender\n"
        'abc\tcommon_voice_pt_1.wav\tx\t"Lembre-se", disse.\tfemale\n', encoding="utf-8")
    (r,) = cv_rows(d)
    assert r["id"] == "common_voice_pt_1" and r["text"] == "lembre se disse" and r["gender"] == "female"


def _tar(entries):
    buf = _io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, data in entries:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, _io.BytesIO(data))
    buf.seek(0)
    return buf


def test_extract_filters_and_refuses_escaping_paths(tmp_path):
    from pathlib import Path

    n = _extract(_tar([("x/._a.wav", b"meta"), ("x/a.wav", b"ok")]), tmp_path,
                 lambda p: None if p.name.startswith("._") else Path(p.name))
    assert n == 1 and (tmp_path / "a.wav").read_bytes() == b"ok"
    with pytest.raises(ValueError):
        _extract(_tar([("evil.wav", b"x")]), tmp_path, lambda p: Path("..") / "evil.wav")
