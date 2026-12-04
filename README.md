# ptbr-asr-bench

Benchmark for Brazilian Portuguese speech recognition: accuracy (WER) and speed (RTF) of
every model on the same public test sets, the same text normalization and the same machine.

**Results: https://gustavocuozzo.github.io/ptbr-asr-bench/**

* **Public test sets**: LapsBM, FLEURS, Multilingual LibriSpeech and Common Voice 21.0, each
  with a script that downloads the original release and writes the references.
* **One normalization** for every model and every test set, applied to hypotheses and
  references alike (numbers spelled out, lowercase, no punctuation).
* **WER and RTF from the same run**: every run covers the whole test set and times each
  utterance, so accuracy and speed always refer to the same audio.
* **Private test sets** (telephone call-center speech) are reported as aggregated rows only;
  their audio and transcripts never leave the private environment.
* **Whisper** baselines built in through faster-whisper; any other model plugs in through a
  small adapter class kept in your own package.

## Test sets

| Name | Corpus | Speech | Utterances | Hours | Sample rate | License |
|:--|:--|:--|--:|--:|--:|:--|
| `lapsbm` | [LapsBM 1.4](https://huggingface.co/datasets/falabrasil/lapsbm) (UFPA/FalaBrasil) | read, 35 speakers, uncontrolled rooms | 700 | 0.90 | 22.05 kHz | MIT |
| `fleurs` | [FLEURS](https://huggingface.co/datasets/google/fleurs) `pt_br` test | read Wikipedia sentences | 919 | 3.24 | 16 kHz | CC BY 4.0 |
| `mls` | [Multilingual LibriSpeech](https://www.openslr.org/94/) Portuguese test | audiobooks | 871 | 3.74 | 16 kHz | CC BY 4.0 |
| `cv` | [Common Voice 21.0](https://datacollective.mozillafoundation.org/) `pt` test | crowd-sourced read sentences | 9,605 | 12.83 | mp3 | CC0 |
| `callcenter-a`, `-b`, `-c` | private | telephone, spontaneous | 946 / 1,861 / 2,570 | 0.63 / 1.35 / 1.79 | 8 kHz | private, aggregated rows only |

```bash
ptbr-bench prepare lapsbm      # 35 archives from Hugging Face, 141 MB
ptbr-bench prepare fleurs      # test.tsv and audio/test.tar.gz from Hugging Face, 621 MB
ptbr-bench prepare mls         # streams the full corpus (10 GB) and keeps only test/ (--mls-tar for a local copy)
ptbr-bench prepare cv --cv-dir /path/to/cv-corpus-21.0-2025-03-14/pt
```

Common Voice is distributed by the Mozilla Data Collective after sign-in: download
`cv-corpus-21.0-2025-03-14` for Portuguese, extract it and pass its `pt` folder. The clips
are referenced in place.

Each command writes `data/<name>/test.jsonl` (id, audio path, reference, duration). The
references are the original transcripts passed through the preparation chain of
`src/ptbr_asr_bench/normalize.py` (the rules we use to prepare training data), with numbers
already spelled out. Utterance ids are the original file names with a dataset prefix
(`fleurs_pt_br_<file>`, `mls_pt_<file>`, `common_voice_pt_<n>`, `<speaker>-<n>` for LapsBM).

## Scoring

* **Normalization.** Hypothesis and reference both go through `normalize`: known spaced
  acronyms collapsed ("I N S S" → "inss"), degrees, percentages, ordinals and numbers
  spelled out (`num2words`, pt_BR), lowercase, "ü" → "u", "email" → "e-mail",
  punctuation and digits removed, and finally hyphens turned into spaces. That last step
  is needed because the references disagree on hyphens: Common Voice writes "lembre se",
  the other sets write "disse-lhe". Splitting them on both sides means a model is never
  penalized for hyphenating or not. Apart from that, the references are already in this
  form (a test checks it). Annotation tags such as `<UNK>` (unintelligible speech in the
  private sets) are removed from references, so words a model outputs there count as
  insertions.
* **WER** is the corpus WER (total edits / total reference words) with a 95% bootstrap
  interval over utterances. Substitutions, deletions and insertions are also reported
  separately, as % of reference words. **CER** is the same at character level.
* **RTF** is total processing time / total audio duration, measured around the model's
  `transcribe` call only (audio loading and resampling excluded), batch size 1, after a
  short warm-up. A failed utterance counts as an empty hypothesis and is left out of RTF.

### Measuring speed

RTF is comparable only between runs on the same machine with the same settings. Runs are
named `<model>@<hardware-tag>` and the tag goes into every table. For the published CPU
results, all models run on one server, inside containers, one run at a time: an Intel Xeon
Platinum 8259CL at 2.5 GHz with 4 physical cores (8 threads) and 32 GB of memory, no GPU,
4 threads per model. Models served over the network (a speech server in another container
on the same host) include the protocol and the local network in their RTF; the tables mark
them.

## Quick start

```bash
pip install -e ".[faster-whisper,dev]"

ptbr-bench prepare fleurs
ptbr-bench run --model whisper-small --dataset fleurs --hardware-tag cpu-8t --limit 50   # smoke test
ptbr-bench run --model whisper-small --dataset fleurs --hardware-tag cpu-8t              # resumes
ptbr-bench score --dataset fleurs
ptbr-bench report                                   # results/tables/overview.md
pytest
```

A run is resumable: rerunning the same command skips the utterances already in
`results/hypotheses/<dataset>/<model>@<tag>.jsonl`. Failed utterances are stored with
`hyp: "error"` and `time_s: -1` and are not retried; delete those lines to retry them.

## Evaluating your own model

1. Write an adapter in your own package: subclass `ptbr_asr_bench.models.ASRModel` and
   implement `transcribe(audio, sr) -> str` (audio is float32 mono at 16 kHz; override
   `_sync` for GPU timing).
2. In a separate working directory, reference it from your own config
   (`type: plugin`, `class: your_package.module:YourModel`) and run
   `ptbr-bench run --models-config ... --datasets-config ...`.
3. Export to this repository under a public label. Only `id`, `hyp`, `time_s`, the label and
   a hardware label are written; configs, paths and machine details stay behind:

```bash
ptbr-bench export --dataset fleurs --run my-model@gpu0 --label my-model --hardware cpu-8t \
  --to /path/to/ptbr-asr-bench/results
# private test sets (internal: true in datasets.yaml): aggregated rows only
ptbr-bench export --dataset my-private-set --internal --run my-model@gpu0 \
  --label my-model --hardware cpu-8t --to /path/to/ptbr-asr-bench/results
```

## Contamination checks

```bash
# Common Voice: clip-level overlap between a release's pt test.tsv and your training manifests
ptbr-bench contamination cv-clips --cv-test-tsv cv-corpus-21.0-2025-03-14/pt/test.tsv \
  --train-manifests train_manifest.jsonl
# Any test set: exact normalized-sentence overlap with your training transcripts
ptbr-bench contamination text --dataset mls --train-texts train_text.txt
```

## Layout

```
configs/            models.yaml (Whisper baselines), datasets.yaml (public test sets)
src/ptbr_asr_bench/ prepare, normalize (+ text_ptbr), data, models/, run, metrics, score, report, export, contamination, cli
results/            refs/, hypotheses/, tables/; scores/ (regenerable) and internal/ are git-ignored
tests/
```

## Credits

LapsBM: Laboratório de Processamento de Sinais (LaPS/FalaBrasil), UFPA. FLEURS: Conneau et
al., 2022. Multilingual LibriSpeech: Pratap et al., 2020. Common Voice: Mozilla Foundation.
Each test set keeps its own license (table above).
