"""Lệnh `cvmatch retrieve jd|cv <mã>`: chạy riêng bước 2 cho một JD hoặc CV và in danh sách ứng viên."""

import json

from cvmatch.web_api.matching_service import config_and_encoder
from cvmatch.shared.database import connect
from cvmatch.shared.knowledge_base.database_store import load_snapshot_db
from cvmatch.stage2_find_candidates.find_candidates import retrieve_cv_to_jds, retrieve_jd_to_cvs


def run(args):
    settings, _ = config_and_encoder(args.config_dir)
    with connect(args.url) as db_connection:
        snapshot = load_snapshot_db(db_connection, settings.ontology_version)
        fn = retrieve_jd_to_cvs if args.cmd == "jd" else retrieve_cv_to_jds
        opts = {"require_recommendable": False} if args.cmd == "cv" else {}
        out = fn(db_connection, settings, snapshot, args.id, K=args.k, views=args.views, persist=not args.no_log, **opts)
    print(json.dumps({**vars(out), "candidates": out.candidates[:args.top]}, ensure_ascii=False, indent=2))
    return 0


def register(sub):
    commands = sub.add_parser("retrieve").add_subparsers(dest="cmd", required=True)
    for direction in ("jd", "cv"):
        cmd = commands.add_parser(direction)
        cmd.add_argument("id")
        cmd.add_argument("--k", type=int)
        cmd.add_argument("--top", type=int)
        cmd.add_argument("--views")
        cmd.add_argument("--no-log", action="store_true")
        cmd.add_argument("--config-dir")
        cmd.add_argument("--url")
        cmd.set_defaults(func=run)
