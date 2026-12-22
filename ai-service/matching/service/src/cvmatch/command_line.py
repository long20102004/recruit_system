"""Điểm vào dòng lệnh `cvmatch`. Mỗi bước đăng ký các lệnh con của mình trong file commands.py của bước đó."""

from __future__ import annotations

import argparse
import json
import sys


def _cmd_db_migrate(args: argparse.Namespace) -> int:
    from cvmatch.shared.database import migrate

    ran = migrate(args.url)
    print("Da chay:", ", ".join(ran) if ran else "(khong co migration moi)")
    return 0


def _cmd_db_status(args: argparse.Namespace) -> int:
    from cvmatch.shared.database import applied_migrations, connect, list_tables

    with connect(args.url, autocommit=True) as db_connection:
        print("Migrations:", ", ".join(sorted(applied_migrations(db_connection))) or "(chua co)")
        tables = list_tables(db_connection)
        print(f"{len(tables)} bang:", ", ".join(tables))
    return 0


def _cmd_db_versions(args: argparse.Namespace) -> int:
    """Cac bo khoa phien ban dang co trong kho (sau reprocess co ban song song) va bo dang dung (active.yaml)."""
    from cvmatch.shared.settings import load_settings
    from cvmatch.shared.database import connect

    v = load_settings(args.config_dir).versions
    active = (v.ontology_version, v.pipeline_version, v.embed_model)
    with connect(args.url) as db_connection:
        cv = {(r["ontology_version"], r["pipeline_version"], r["embed_model"]): r["n"] for r in db_connection.execute(
            "SELECT ontology_version, pipeline_version, embed_model, count(*) AS n FROM cv"
            " WHERE status = 'active' AND is_latest GROUP BY 1, 2, 3")}
        jd = {(r["ontology_version"], r["pipeline_version"], r["embed_model"]): r["n"] for r in db_connection.execute(
            "SELECT ontology_version, pipeline_version, embed_model, count(DISTINCT jd_id) AS n FROM jd"
            " WHERE status = 'open' GROUP BY 1, 2, 3")}
    print(f"{'':2} {'ontology_version':22} {'pipeline':10} {'embed_model':24} {'CV':>6} {'JD mo':>6}")
    for k in sorted(set(cv) | set(jd) | {active}):
        print(f"{'*' if k == active else ' ':2} {k[0] or '-':22} {k[1]:10} {k[2]:24} {cv.get(k, 0):>6} {jd.get(k, 0):>6}")
    print("* = bo khoa cua active.yaml. Chuyen phien ban: reprocess cv + jd -> danh gia (eval export-features) -> sua active.yaml.")
    return 0


def _cmd_config_show(args: argparse.Namespace) -> int:
    from cvmatch.shared.settings import load_settings

    settings = load_settings(args.config_dir)
    print(json.dumps(settings.versions.model_dump(), ensure_ascii=False, indent=2))
    print("config_hash:", settings.config_hash())
    return 0


def _cmd_kb_import(args: argparse.Namespace) -> int:
    from cvmatch.shared.database import connect
    from cvmatch.shared.knowledge_base.database_store import import_snapshot, load_snapshot_db

    with connect(args.url) as db_connection:
        version = import_snapshot(db_connection, args.path, replace=args.replace)
        kb_snapshot = load_snapshot_db(db_connection, version)
    print(f"Da nap {version}: {len(kb_snapshot.skills)} ky nang, {len(kb_snapshot.title_map)} alias chuc danh, "
          f"{len(kb_snapshot.level_map)} alias cap bac, {len(kb_snapshot.major_map)} alias nganh, {len(kb_snapshot.ambiguous)} alias de nham")
    print(f"Dat `ontology_version: {version}` trong config/active.yaml de dung mac dinh.")
    return 0


def _cmd_kb_list(args: argparse.Namespace) -> int:
    from cvmatch.shared.database import connect
    from cvmatch.shared.knowledge_base.database_store import list_versions

    with connect(args.url) as db_connection:
        for r in list_versions(db_connection):
            print(r["ontology_version"], r["imported_at"], "dev" if r["include_candidate"] else "")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="cvmatch")
    sub = p.add_subparsers(dest="group", required=True)

    db = sub.add_parser("db", help="quan ly schema PostgreSQL")
    dbs = db.add_subparsers(dest="cmd", required=True)
    m = dbs.add_parser("migrate", help="chay cac migration chua chay")
    m.add_argument("--url", default=None)
    m.set_defaults(func=_cmd_db_migrate)
    s = dbs.add_parser("status", help="liet ke migration va bang")
    s.add_argument("--url", default=None)
    s.set_defaults(func=_cmd_db_status)
    dv = dbs.add_parser("versions", help="cac bo khoa phien ban trong kho (CV / JD mo) va bo dang dung")
    dv.add_argument("--config-dir", default=None)
    dv.add_argument("--url", default=None)
    dv.set_defaults(func=_cmd_db_versions)

    settings = sub.add_parser("config", help="cau hinh co phien ban")
    cfgs = settings.add_subparsers(dest="cmd", required=True)
    sh = cfgs.add_parser("show", help="in bo khoa phien ban va config_hash")
    sh.add_argument("--config-dir", default=None)
    sh.set_defaults(func=_cmd_config_show)

    kb = sub.add_parser("kb", help="ban chup Knowledge Base")
    kbs = kb.add_subparsers(dest="cmd", required=True)
    ki = kbs.add_parser("import", help="nap thu muc snapshot (build_kb/out/snapshot/<version>) vao Postgres")
    ki.add_argument("path")
    ki.add_argument("--replace", action="store_true", help="ghi de ban -dev da nap")
    ki.add_argument("--url", default=None)
    ki.set_defaults(func=_cmd_kb_import)
    kl = kbs.add_parser("list", help="cac ban chup da nap")
    kl.add_argument("--url", default=None)
    kl.set_defaults(func=_cmd_kb_list)

    from cvmatch.stage1_prepare_documents import commands as ingest_cli

    ingest_cli.register(sub)

    from cvmatch.stage2_find_candidates import commands as retrieve_cli

    retrieve_cli.register(sub)

    from cvmatch.stage3_score_and_rank import commands as rerank_cli

    rerank_cli.register(sub)

    from cvmatch.stage4_explain import commands as explain_cli

    explain_cli.register(sub)

    from cvmatch.evaluation import commands as eval_cli

    eval_cli.register(sub)

    from cvmatch.web_api import commands as api_cli

    api_cli.register(sub)

    from cvmatch.demo import commands as demo_cli

    demo_cli.register(sub)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
