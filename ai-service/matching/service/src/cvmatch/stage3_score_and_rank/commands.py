"""Lệnh `cvmatch rerank <run_id>`: chấm lại (bước 3) các ứng viên của một lượt tìm kiếm đã lưu."""

import json

from cvmatch.web_api.matching_service import config_and_encoder
from cvmatch.shared.database import connect
from cvmatch.shared.knowledge_base.database_store import load_snapshot_db
from cvmatch.stage3_score_and_rank.rank_candidates import rerank_cv_to_jds, rerank_jd_to_cvs


def run(args):
    settings, encoder = config_and_encoder(args.config_dir)
    with connect(args.url) as db_connection:
        snapshot = load_snapshot_db(db_connection, settings.ontology_version)
        run = db_connection.execute("SELECT direction, query_id FROM match_run WHERE run_id = %s", (args.run_id,)).fetchone()
        if run is None:
            raise SystemExit("khong co retrieval run")
        ids = [r["item_id"] for r in db_connection.execute(
            "SELECT item_id FROM retrieval_candidate WHERE run_id = %s ORDER BY final_rank", (args.run_id,))]
        reverse = run["direction"] == "cv_to_jd"
        fn = rerank_cv_to_jds if reverse else rerank_jd_to_cvs
        out = fn(db_connection, settings, snapshot, run["query_id"], N=args.n, reference_month=args.reference_month, encoder=encoder,
                 **{"jd_ids" if reverse else "cv_ids": ids})
    print(json.dumps({"run_id": out.run_id, "degraded": out.degraded, "items": [
        {"item_id": r.scored.item_id, "rank": r.scored.rank, "score": r.scored.display_score} for r in out.results[:args.top]
    ]}, indent=2))
    return 0


def register(sub):
    cmd = sub.add_parser("rerank")
    cmd.add_argument("run_id")
    cmd.add_argument("--n", type=int)
    cmd.add_argument("--top", type=int, default=30)
    cmd.add_argument("--ref-ym", dest="reference_month")
    cmd.add_argument("--config-dir")
    cmd.add_argument("--url")
    cmd.set_defaults(func=run)
