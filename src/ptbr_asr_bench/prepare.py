"""Download the public test sets and write their manifests (`ptbr-bench prepare <name>`).

Each set ends up in <out>/<name>/ with its audio and a test.jsonl manifest (see data.py).
The `text` of each line is the reference, written by the preparation chain of normalize.py
from the original transcript. Utterance ids are the original file names with a dataset
prefix.

| name   | source                                                  | license   |
|--------|---------------------------------------------------------|-----------|
| lapsbm | LapsBM 1.4 (UFPA), huggingface.co/datasets/falabrasil/lapsbm | MIT  |
| fleurs | FLEURS pt_br test, huggingface.co/datasets/google/fleurs | CC BY 4.0 |
| mls    | Multilingual LibriSpeech Portuguese test (OpenSLR 94), flac | CC BY 4.0 |
| cv     | Common Voice 21.0 pt test (cv-corpus-21.0-2025-03-14)   | CC0       |

Common Voice is distributed by the Mozilla Data Collective after sign-in, so `cv` reads an
already extracted copy (--cv-dir .../cv-corpus-21.0-2025-03-14/pt) and references the clips
in place. MLS is only distributed as the full corpus (about 10 GB); the archive is
streamed and only the test folder is written to disk (--mls-tar uses a local copy).
"""

from __future__ import annotations

import csv
import json
import logging
import shutil
import tarfile
import urllib.request
from pathlib import Path, PurePosixPath
from typing import IO, Callable, Iterable

from .normalize import prepare_cv, prepare_fleurs, prepare_lapsbm, prepare_mls

log = logging.getLogger(__name__)

LAPSBM_URL = "https://huggingface.co/datasets/falabrasil/lapsbm/resolve/main/data/test/LapsBM-{spk}/LapsBM-{spk}.tar.gz"
LAPSBM_SPEAKERS = (
    "F004 F006 F012 F013 F014 F015 F019 F025 F026 F035 "
    "M001 M002 M003 M005 M007 M008 M009 M010 M011 M016 M017 M018 M020 M021 M022 "
    "M023 M024 M027 M028 M029 M030 M031 M032 M033 M034"
).split()
FLEURS_URL = "https://huggingface.co/datasets/google/fleurs/resolve/main/data/pt_br/{path}"
MLS_URL = "https://dl.fbaipublicfiles.com/mls/mls_portuguese.tar.gz"
CV_RELEASE = "cv-corpus-21.0-2025-03-14"


# --- helpers ------------------------------------------------------------------------------


def _open(url_or_path: str) -> IO[bytes]:
    if url_or_path.startswith(("http://", "https://")):
        log.info("downloading %s", url_or_path)
        return urllib.request.urlopen(url_or_path)  # noqa: S310 (fixed https URLs)
    return open(url_or_path, "rb")


def _extract(stream: IO[bytes], dest: Path, keep: Callable[[PurePosixPath], Path | None]) -> int:
    """Stream a .tar.gz and write the regular files for which keep() returns a path
    relative to dest. Paths are checked to stay inside dest."""
    n = 0
    dest = dest.resolve()
    with tarfile.open(fileobj=stream, mode="r|gz") as tar:
        for m in tar:
            if not m.isfile():
                continue
            rel = keep(PurePosixPath(m.name))
            if rel is None:
                continue
            target = (dest / rel).resolve()
            if dest not in target.parents:
                raise ValueError(f"unsafe path in archive: {m.name}")
            target.parent.mkdir(parents=True, exist_ok=True)
            src = tar.extractfile(m)
            with open(target, "wb") as f:
                shutil.copyfileobj(src, f)
            n += 1
    return n


def _duration(path: Path) -> float:
    import soundfile as sf

    return float(sf.info(str(path)).duration)


def write_manifest(rows: Iterable[dict], path: Path) -> int:
    rows = sorted(rows, key=lambda r: r["id"])
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    log.info("%s: %d utterances, %.2f h", path, len(rows), sum(r["duration"] for r in rows) / 3600)
    return len(rows)


# --- datasets -----------------------------------------------------------------------------


def lapsbm_rows(root: Path) -> list[dict]:
    """root holds LapsBM-<spk>/LapsBM_<nnnn>.{wav,txt}."""
    rows = []
    for txt in sorted(root.glob("LapsBM-*/LapsBM_*.txt")):
        spk = txt.parent.name.split("-")[1]
        num = txt.stem.split("_")[1]
        text = prepare_lapsbm(txt.read_text(encoding="utf-8"))
        wav = txt.with_suffix(".wav")
        if not text or not wav.exists():
            continue
        rows.append({"id": f"{spk}-{num}".lower(), "audio_filepath": str(wav.relative_to(root.parent)),
                     "text": text, "duration": _duration(wav), "speaker": spk, "gender": spk[0]})
    return rows


def prepare_lapsbm_set(out: Path) -> Path:
    d = out / "lapsbm"
    audio = d / "audio"
    for spk in LAPSBM_SPEAKERS:
        if (audio / f"LapsBM-{spk}").is_dir():
            continue

        def keep(p: PurePosixPath, spk=spk):
            # the archives also carry macOS "._*" metadata files
            if p.name.startswith("._") or p.suffix not in (".wav", ".txt"):
                return None
            return Path(f"LapsBM-{spk}") / p.name

        with _open(LAPSBM_URL.format(spk=spk)) as s:
            _extract(s, audio, keep)
    write_manifest(lapsbm_rows(audio), d / "test.jsonl")
    return d / "test.jsonl"


def fleurs_rows(tsv: Path, audio: Path) -> list[dict]:
    """tsv: data/pt_br/test.tsv (id, file, raw transcription, transcription, ...)."""
    rows = []
    with open(tsv, encoding="utf-8") as f:
        for r in csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            stem = Path(r[1]).stem
            text = prepare_fleurs(r[3])
            wav = audio / r[1]
            if not text:
                continue
            rows.append({"id": f"fleurs_pt_br_{stem}", "audio_filepath": str(wav.relative_to(tsv.parent)),
                         "text": text, "duration": _duration(wav), "raw_text": r[2]})
    return rows


def prepare_fleurs_set(out: Path) -> Path:
    d = out / "fleurs"
    d.mkdir(parents=True, exist_ok=True)
    tsv = d / "test.tsv"
    if not tsv.exists():
        with _open(FLEURS_URL.format(path="test.tsv")) as s, open(tsv, "wb") as f:
            shutil.copyfileobj(s, f)
    audio = d / "audio"
    if not audio.is_dir():
        with _open(FLEURS_URL.format(path="audio/test.tar.gz")) as s:
            _extract(s, audio, lambda p: Path(p.name) if p.suffix == ".wav" else None)
    write_manifest(fleurs_rows(tsv, audio), d / "test.jsonl")
    return d / "test.jsonl"


def mls_rows(test_dir: Path) -> list[dict]:
    """test_dir: mls_portuguese/test (transcripts.txt, audio/<spk>/<book>/<id>.flac)."""
    rows = []
    with open(test_dir / "transcripts.txt", encoding="utf-8") as f:
        for line in f:
            uid, raw = line.rstrip("\n").split("\t", 1)
            spk, book, _ = uid.split("_")
            flac = test_dir / "audio" / spk / book / f"{uid}.flac"
            text = prepare_mls(raw)
            if not text:
                continue
            rows.append({"id": f"mls_pt_{uid}", "audio_filepath": str(flac.relative_to(test_dir.parent)),
                         "text": text, "duration": _duration(flac), "speaker": spk})
    return rows


def prepare_mls_set(out: Path, tar: str | None = None) -> Path:
    d = out / "mls"
    test_dir = d / "test"
    if not (test_dir / "transcripts.txt").exists():

        def keep(p: PurePosixPath):
            parts = p.parts
            if len(parts) > 2 and parts[1] == "test":
                return Path(*parts[1:])
            return None

        with _open(tar or MLS_URL) as s:
            _extract(s, d, keep)
    write_manifest(mls_rows(test_dir), d / "test.jsonl")
    return d / "test.jsonl"


def cv_rows(cv_dir: Path) -> list[dict]:
    """cv_dir: <release>/pt with test.tsv and clips/."""
    rows = []
    with open(cv_dir / "test.tsv", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            text = prepare_cv(r["sentence"])
            if not text:
                continue
            clip = (cv_dir / "clips" / r["path"]).resolve()
            rows.append({"id": Path(r["path"]).stem, "audio_filepath": str(clip), "text": text,
                         "duration": _duration(clip), "speaker": r["client_id"], "gender": r.get("gender", "")})
    return rows


def prepare_cv_set(out: Path, cv_dir: str | None) -> Path:
    if not cv_dir:
        raise SystemExit(f"cv: download {CV_RELEASE} pt from the Mozilla Data Collective, extract it "
                         f"and pass --cv-dir <...>/{CV_RELEASE}/pt")
    p = Path(cv_dir)
    if CV_RELEASE not in str(p.resolve()):
        log.warning("%s does not look like %s; references may differ from the published ones", p, CV_RELEASE)
    d = out / "cv"
    write_manifest(cv_rows(p), d / "test.jsonl")
    return d / "test.jsonl"


DATASETS = ("lapsbm", "fleurs", "mls", "cv")


def prepare(name: str, out: str = "data", cv_dir: str | None = None, mls_tar: str | None = None) -> Path:
    o = Path(out)
    if name == "lapsbm":
        return prepare_lapsbm_set(o)
    if name == "fleurs":
        return prepare_fleurs_set(o)
    if name == "mls":
        return prepare_mls_set(o, mls_tar)
    if name == "cv":
        return prepare_cv_set(o, cv_dir)
    raise ValueError(f"unknown dataset {name!r}; choose from {DATASETS}")
