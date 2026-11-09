"""Command line: ptbr-bench {prepare,run,score,report,export,contamination}."""

from __future__ import annotations

import argparse
import json
import logging


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="ptbr-bench", description="Brazilian Portuguese ASR benchmark")
    p.add_argument("-v", "--verbose", action="store_true")
    sub = p.add_subparsers(dest="cmd", required=True)

    pr = sub.add_parser("prepare", help="download a public test set and write its manifest")
    pr.add_argument("dataset", choices=["lapsbm", "fleurs", "mls", "cv"])
    pr.add_argument("--out", default="data")
    pr.add_argument("--cv-dir", help="extracted cv-corpus-21.0-2025-03-14/pt (required for cv)")
    pr.add_argument("--mls-tar", help="local mls_portuguese.tar.gz instead of downloading it")

    r = sub.add_parser("run", help="transcribe a dataset with a model")
    r.add_argument("--model", required=True)
    r.add_argument("--dataset", required=True)
    r.add_argument("--models-config", default="configs/models.yaml")
    r.add_argument("--datasets-config", default="configs/datasets.yaml")
    r.add_argument("--limit", type=int)
    r.add_argument("--warmup", type=int, default=3)
    r.add_argument("--hardware-tag", help="short label for the machine, e.g. cpu-8t or a10")

    s = sub.add_parser("score", help="score all runs of a dataset")
    s.add_argument("--dataset", required=True)
    s.add_argument("--internal", action="store_true", help="dataset lives under results/internal")
    s.add_argument("--runs", nargs="*", help="run names (<model>@<hardware>); default: all")
    s.add_argument("--n-boot", type=int, default=1000)

    o = sub.add_parser("report", help="overview tables across datasets (tables/overview.md)")
    o.add_argument("--internal", action="store_true")

    e = sub.add_parser("export", help="copy a run to a public results tree under a public label")
    e.add_argument("--dataset", required=True)
    e.add_argument("--run", required=True, help="run name, e.g. my-model@cpu-8t")
    e.add_argument("--label", required=True, help="public model name, e.g. my-model-preview")
    e.add_argument("--hardware", required=True, help="public hardware label, e.g. cpu-8t")
    e.add_argument("--to", required=True, help="results/ folder of the public repository")
    e.add_argument("--source", default="proprietary model")
    e.add_argument("--summary-only", action="store_true",
                   help="export only aggregated rows (mandatory for internal datasets)")
    e.add_argument("--internal", action="store_true", help="dataset lives under results/internal")

    c = sub.add_parser("contamination", help="train/test overlap checks")
    csub = c.add_subparsers(dest="check", required=True)
    cc = csub.add_parser("cv-clips")
    cc.add_argument("--cv-test-tsv", required=True)
    cc.add_argument("--train-manifests", nargs="+", required=True)
    ct = csub.add_parser("text")
    ct.add_argument("--dataset", required=True)
    ct.add_argument("--train-texts", nargs="+", required=True)
    ct.add_argument("--subset")
    ct.add_argument("--min-words", type=int, default=4)
    ct.add_argument("--internal", action="store_true")

    a = p.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if a.verbose else logging.INFO, format="%(levelname)s %(message)s")

    if a.cmd == "prepare":
        from .prepare import prepare

        print(prepare(a.dataset, a.out, a.cv_dir, a.mls_tar))
    elif a.cmd == "run":
        from .run import run

        run(a.model, a.dataset, a.models_config, a.datasets_config, a.limit, a.warmup, a.hardware_tag)
    elif a.cmd == "score":
        from .score import score

        score(a.dataset, a.internal, a.runs, a.n_boot)
        print("tables written to results/" + ("internal/" if a.internal else "") + "tables/")
    elif a.cmd == "report":
        from .report import overview

        print(overview(a.internal))
    elif a.cmd == "export":
        from . import export as ex

        if a.summary_only or a.internal:
            print(ex.export_summary(a.dataset, a.run, a.label, a.hardware, a.to, a.internal))
        else:
            print(ex.export_hypotheses(a.dataset, a.run, a.label, a.hardware, a.to, a.source))
    elif a.cmd == "contamination":
        from . import contamination as ct_mod

        if a.check == "cv-clips":
            res = ct_mod.check_cv_clips(a.cv_test_tsv, a.train_manifests)
        else:
            res = ct_mod.check_text_overlap(a.dataset, a.train_texts, a.subset, a.min_words, a.internal)
        print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
