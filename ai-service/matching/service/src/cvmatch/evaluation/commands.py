"""Lệnh `cvmatch eval ...`: chạy các công cụ đánh giá."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def cmd_golden(args: argparse.Namespace) -> int:
    from cvmatch.shared.settings import load_settings
    from cvmatch.shared.database import connect
    from cvmatch.shared.knowledge_base.skill_matcher import SkillMatcher
    from cvmatch.shared.knowledge_base.snapshot import KBSnapshot
    from cvmatch.shared.knowledge_base.database_store import load_snapshot_db
    from cvmatch.shared.ai_models import get_encoder
    from cvmatch.evaluation.golden.runner import benchmark, run_golden
    from cvmatch.evaluation.golden.reference import ReferenceBertScorer

    ov = {"bertscore": {"canonicalize_aliases": False, "mask_numbers": False}} if args.bare else {}
    settings = load_settings(args.config_dir, overrides=ov)
    if args.kb_dir:
        kb_snapshot = KBSnapshot.from_dir(args.kb_dir)
    else:
        with connect(args.url) as db_connection:
            kb_snapshot = load_snapshot_db(db_connection, settings.ontology_version)
    scorer = ReferenceBertScorer(get_encoder(settings), settings.bertscore, SkillMatcher(kb_snapshot))
    rep = run_golden(scorer, bare=args.bare)
    md = rep.to_markdown()
    if args.bench:
        md += "\n## Chi phí\n\n```json\n" + json.dumps(benchmark(scorer), ensure_ascii=False, indent=2) + "\n```\n"
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(md, encoding="utf-8")
    for s in ("S1", "S2", "S3"):
        p, n = rep.passed(s)
        print(f"{s}: {p}/{n} dat; khong dat: {', '.join(rep.failed_ids(s)) or '-'}")
    if args.bare:
        print("lech lon nhat so voi file 10: %.4f (%s)" % rep.max_diff_vs_doc())
    p, n = rep.passed("S2")
    return 0 if p >= 25 else 1   # G1: giu cau hinh khi S2 dat >= 25/26


def cmd_coverage(args: argparse.Namespace) -> int:
    from cvmatch.shared.settings import load_settings
    from cvmatch.evaluation.module1_coverage import coverage_from_dirs

    if not args.cv and not args.jd:
        print("can --cv va/hoac --jd")
        return 2
    settings = load_settings(args.config_dir)
    tok, unit = None, "từ"
    if args.tokenizer:
        from transformers import AutoTokenizer

        e = settings.models.embed
        hf = AutoTokenizer.from_pretrained(e.model, revision=e.revision)
        tok, unit = (lambda s: hf.tokenize(s)), "token bge-m3"
    rep = coverage_from_dirs(args.cv, args.jd, settings, tokenizer=tok, len_unit=unit)
    md = rep.to_markdown()
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(md, encoding="utf-8")
    print(f"CV {rep.n_cv}/{rep.n_cv_files} hop le · JD {rep.n_jd}/{rep.n_jd_files} hop le -> {args.out}")
    for f in rep.features:
        on, failed = rep.feature_on(f)
        print(f"  {f}: {'-' if on is None else ('bat' if on else 'TAT (' + ', '.join(failed) + ')')}")
    print("de xuat features_enabled:", rep.suggested_features())
    return 0


def _cfg_enc(args, overrides=None):
    from cvmatch.web_api.matching_service import config_and_encoder

    if getattr(args, "kb_version", None):
        overrides = {**(overrides or {}), "ontology_version": args.kb_version}
    return config_and_encoder(args.config_dir, fake=True if getattr(args, "fake_encoder", False) else None,
                              overrides=overrides)


def cmd_split(args: argparse.Namespace) -> int:
    from cvmatch.shared.database import connect
    from cvmatch.evaluation.labels import load_graded, split_dev_test

    labels = load_graded(args.labels)
    with connect(args.url) as db_connection:
        if args.direction == "jd_to_cv":
            grp = {r["jd_id"]: r["role_group"] for r in db_connection.execute(
                "SELECT m.jd_id, m.role_group FROM jd_meta m JOIN jd USING (jd_id, version) WHERE jd.is_latest")}
        else:
            grp = {str(r["cv_id"]): r["role_group"] for r in db_connection.execute("SELECT cv_id, role_group FROM cv_meta")}
    split = split_dev_test({q: grp.get(q) for q in labels.queries}, seed=args.seed)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(split, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    Path(args.out).with_suffix(".groups.json").write_text(
        json.dumps({q: grp.get(q) for q in labels.queries}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"dev {list(split.values()).count('dev')} · test {list(split.values()).count('test')} -> {args.out}")
    return 0


def cmd_kappa(args: argparse.Namespace) -> int:
    from cvmatch.evaluation.labels import kappa_report, load_graded

    print(json.dumps(kappa_report(load_graded(args.labels)), ensure_ascii=False, indent=2))
    return 0


def _svc_fresh(args):
    """Services tren DB rieng (tao moi) cho thi nghiem nap du lieu (bat bien, G2)."""
    from datetime import datetime

    from cvmatch.web_api.run_from_files import create_database
    from cvmatch.web_api.matching_service import MatchingService
    from cvmatch.shared.database import connect, db_url, migrate
    from cvmatch.shared.knowledge_base.database_store import import_snapshot, read_snapshot_dir

    url = create_database(args.url or db_url(), f"cvmatch_eval_{datetime.now():%Y%m%d_%H%M%S}")
    migrate(url)
    with connect(url) as db_connection:
        version = import_snapshot(db_connection, args.kb_dir) if args.kb_dir else None
    settings, enc = _cfg_enc(args, {"ontology_version": version} if version else None)
    print(f"database rieng: {url.split('dbname=')[-1] if 'dbname=' in url else url}")
    return MatchingService(settings, url=url, encoder=enc, hmac_key="eval-local-key")


def cmd_invariance(args: argparse.Namespace) -> int:
    from cvmatch.evaluation.fairness_invariance import run_invariance

    cvs = [(f.name, json.loads(f.read_text(encoding="utf-8"))) for f in sorted(Path(args.cv_dir).glob("*.json"))]
    cvs = cvs[: args.limit]
    jd_p = Path(args.jd)
    jds = [json.loads(f.read_text(encoding="utf-8")) for f in (sorted(jd_p.glob("*.json")) if jd_p.is_dir() else [jd_p])]
    with _svc_fresh(args) as svc:
        rep = run_invariance(svc, cvs, jds, reference_month=args.reference_month)
    md = rep.to_markdown()
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(md, encoding="utf-8")
    print(md)
    return 0 if rep.ok() else 1


def cmd_prep_sample(args: argparse.Namespace) -> int:
    from cvmatch.shared.database import connect
    from cvmatch.evaluation.preprocessing_quality import export_sample

    with connect(args.url) as db_connection:
        names = {r["skill_id"]: r["name"] for r in db_connection.execute(
            "SELECT DISTINCT ON (skill_id) skill_id, name FROM skill_ontology ORDER BY skill_id")}
        print(export_sample(db_connection, args.out, n_cv=args.n_cv, n_jd=args.n_jd, seed=args.seed, names=names))
    return 0


def cmd_fp16(args: argparse.Namespace) -> int:
    from cvmatch.shared.settings import load_settings
    from cvmatch.shared.database import connect
    from cvmatch.shared.knowledge_base.snapshot import KBSnapshot
    from cvmatch.shared.knowledge_base.database_store import load_snapshot_db
    from cvmatch.evaluation.fp16_check import check_fp16

    settings = load_settings(args.config_dir)
    if args.kb_dir:
        kb_snapshot = KBSnapshot.from_dir(args.kb_dir)
    else:
        with connect(args.url) as db_connection:
            kb_snapshot = load_snapshot_db(db_connection, settings.ontology_version)
    res = check_fp16(settings, kb_snapshot, threshold=args.threshold)
    md = res.to_markdown()
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(md, encoding="utf-8")
    print(md)
    return 0


def cmd_prep_score(args: argparse.Namespace) -> int:
    from cvmatch.evaluation.preprocessing_quality import score_sample

    print(json.dumps(score_sample(args.path), ensure_ascii=False, indent=2))
    return 0


def cmd_bench(args: argparse.Namespace) -> int:
    import torch

    if args.m11:
        from cvmatch.evaluation.speed_benchmark import run_m11

        return run_m11(args)

    from cvmatch.web_api.matching_service import MatchingService, config_and_encoder
    from cvmatch.evaluation.speed_benchmark import run_bench, to_markdown

    if args.threads:
        torch.set_num_threads(args.threads)
    settings, enc = config_and_encoder(args.config_dir, fake=args.fake_encoder)
    with MatchingService(settings, url=args.url, encoder=enc) as svc:
        rows = run_bench(svc, sizes=[int(x) for x in args.sizes.split(",")], jd_id=args.jd)
        md = to_markdown(rows, device=svc.settings.models.embed.device, threads=torch.get_num_threads(),
                         n_cv=svc.health()["n_cv"])
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(md, encoding="utf-8")
    print(md)
    return 0


def register(sub: argparse._SubParsersAction) -> None:
    ev = sub.add_parser("eval", help="danh gia va thi nghiem")
    evs = ev.add_subparsers(dest="cmd", required=True)

    from cvmatch.evaluation.evaluate_ranking import register_rerank

    register_rerank(evs.add_parser("rerank", help="danh gia rerank v2 va ablations R0–R8"))

    def export_features(args):
        from cvmatch.evaluation.export_features import cmd_export_features

        return cmd_export_features(args)

    def train_ranker(args):
        from cvmatch.evaluation.train_ranker import cmd_train_ranker

        return cmd_train_ranker(args)

    ef = evs.add_parser("export-features", help="xuat feature rerank-12, rerank-L8 va domain_match cho cac cap co nhan")
    ef.add_argument("--pairs", required=True, help="JSONL: jd_id, cv_id, grade, label_source, split")
    ef.add_argument("--out", required=True, help=".csv hoac .parquet (can pyarrow)")
    ef.add_argument("--url", default=None, help="DB chua cap JD/CV")
    ef.add_argument("--kb-url", default=None, help="DB chua KB (mac dinh: cvmatch)")
    ef.add_argument("--ref-ym", dest="reference_month", default=None, help="thang tham chieu YYYY-MM")
    ef.add_argument("--config-dir", default=None)
    ef.set_defaults(func=export_features)

    def retrieval(args):
        from cvmatch.evaluation.evaluate_retrieval import cmd_retrieval

        return cmd_retrieval(args)

    re = evs.add_parser("retrieval", help="danh gia retrieval v2 tren test-rank va R-pool")
    re.add_argument("--data-dir", required=True, help="thu muc reranking-dataset")
    re.add_argument("--manifest", required=True, help="manifest.json cua R-pool")
    re.add_argument("--labels", default=None, help="JSONL da gop (mac dinh labels-v2/R-pool.jsonl)")
    re.add_argument("--out", required=True, help="bao cao Markdown")
    re.add_argument("--url", default="postgresql://cvmatch:cvmatch@127.0.0.1:5433/cvmatch_v2_train")
    re.add_argument("--kb-url", default=None, help="DB chua KB (mac dinh: cvmatch)")
    re.add_argument("--config-dir", default=None)
    re.add_argument("--allow-pending", action="store_true", help="ghi bao cao ANN khi chua gop du nhan")
    re.set_defaults(func=retrieval)

    tr = evs.add_parser("train-ranker", help="huan luyen Model F/L va isotonic tren dev")
    tr.add_argument("--features", required=True, help="feature CSV hoac Parquet tu export-features")
    tr.add_argument("--out", default=None, help="thu muc model (mac dinh tu config)")
    tr.add_argument("--report", default=None, help="tep JSON thong ke train/dev")
    tr.add_argument("--model-rev", default=None, help="phien ban artifact (mac dinh tu config)")
    tr.add_argument("--rounds", type=int, default=None, help="so vong co dinh, khong dung som (M11 T-train)")
    tr.add_argument("--params-f", default=None, help='JSON tham so LightGBM rieng Model F, vd {"feature_fraction":0.6}')
    tr.add_argument("--config-dir", default=None)
    tr.set_defaults(func=train_ranker)

    g = evs.add_parser("golden", help="golden test BERTScore T01-T24, F01-F05 (G1/G2)")
    g.add_argument("--bare", action="store_true", help="mo hinh tran: tat doi alias va che so")
    g.add_argument("--bench", action="store_true", help="kem do chi phi 200 CV x 8 gach x 3 trach nhiem")
    g.add_argument("--out", default=None, help="ghi bao cao Markdown")
    g.add_argument("--kb-dir", default=None)
    g.add_argument("--config-dir", default=None)
    g.add_argument("--url", default=None)
    g.set_defaults(func=cmd_golden)

    c = evs.add_parser("coverage", help="do phu Module 1 (T07): truong nao du de bat feature nao")
    c.add_argument("--cv", default=None, help="thu muc / file CV JSON")
    c.add_argument("--jd", default=None, help="thu muc / file JD JSON")
    c.add_argument("--out", default="research/reports/coverage.md")
    c.add_argument("--tokenizer", action="store_true", help="do do dai gach bang tokenizer bge-m3 (mac dinh: so tu)")
    c.add_argument("--config-dir", default=None)
    c.set_defaults(func=cmd_coverage)

    bn = evs.add_parser("bench", help="S05: thoi gian match theo co pool (first / repeat), Luong C va D")
    bn.add_argument("--sizes", default="10,50,100,200,300")
    bn.add_argument("--jd", default=None, help="jd_id (mac dinh JD mo dau tien)")
    bn.add_argument("--threads", type=int, default=None, help="so luong torch (container: 4)")
    bn.add_argument("--out", default="research/reports/bench.md")
    bn.add_argument("--config-dir", default=None)
    bn.add_argument("--url", default=None)
    bn.add_argument("--fake-encoder", action="store_true")
    bn.add_argument("--m11", action="store_true", help="benchmark M1 with the dedicated 300,000-CV database")
    bn.add_argument("--data-dir", help="locked dataset directory for --m11")
    bn.add_argument("--kb-url", help="database with the KB snapshot for --m11")
    bn.add_argument("--samples", type=int, default=30, help="measured JDs for --m11")
    bn.set_defaults(func=cmd_bench)

    def common(x, *, enc=True):
        x.add_argument("--config-dir", default=None)
        x.add_argument("--url", default=None)
        x.add_argument("--kb-version", default=None, help="ontology_version cua kho dang danh gia (mac dinh active.yaml)")
        if enc:
            x.add_argument("--fake-encoder", action="store_true")

    sp = evs.add_parser("split", help="T14: chia dev/test 50/50 phan tang theo nhom vai tro")
    sp.add_argument("--labels", required=True)
    sp.add_argument("--direction", default="jd_to_cv", choices=["jd_to_cv", "cv_to_jd"])
    sp.add_argument("--seed", type=int, default=13)
    sp.add_argument("--out", default="research/reports/labels/split.json")
    common(sp, enc=False)
    sp.set_defaults(func=cmd_split)

    k = evs.add_parser("kappa", help="T14: do dong thuan hai nguoi cham (kappa, kappa trong so)")
    k.add_argument("labels")
    k.set_defaults(func=cmd_kappa)

    iv = evs.add_parser("invariance", help="T14: thu nghiem bat bien qua ca pipeline (DB rieng)")
    iv.add_argument("--cv-dir", required=True)
    iv.add_argument("--jd", required=True)
    iv.add_argument("--kb-dir", default=None)
    iv.add_argument("--limit", type=int, default=50)
    iv.add_argument("--ref-ym", dest="reference_month", default=None)
    iv.add_argument("--out", default="research/reports/invariance.md")
    common(iv)
    iv.set_defaults(func=cmd_invariance)

    ps = evs.add_parser("prep-sample", help="T14: lay mau 50 CV + 30 JD cho nguoi kiem tien xu ly")
    ps.add_argument("--n-cv", type=int, default=50)
    ps.add_argument("--n-jd", type=int, default=30)
    ps.add_argument("--seed", type=int, default=13)
    ps.add_argument("--out", default="research/reports/prep_sample.jsonl")
    common(ps, enc=False)
    ps.set_defaults(func=cmd_prep_sample)

    f16 = evs.add_parser("fp16", help="T17: kiem lech fp16 so voi fp32 tren golden (< 0,001 moi duoc chuyen)")
    f16.add_argument("--kb-dir", default=None)
    f16.add_argument("--threshold", type=float, default=0.001)
    f16.add_argument("--out", default="research/reports/fp16_check.md")
    f16.add_argument("--config-dir", default=None)
    f16.add_argument("--url", default=None)
    f16.set_defaults(func=cmd_fp16)

    pc = evs.add_parser("prep-score", help="T14: cham file mau tien xu ly da dien gold")
    pc.add_argument("path")
    pc.set_defaults(func=cmd_prep_score)

