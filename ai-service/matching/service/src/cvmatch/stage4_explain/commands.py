"""Hien thi giai thich cua mot cap da cham."""

import json

from cvmatch.shared.settings import load_config
from cvmatch.shared.database import connect
from cvmatch.stage4_explain.explain import explain_from_run


def run(args):
    with connect(args.url) as conn:
        result = explain_from_run(conn, args.run_id, args.item_id, cfg=load_config(args.config_dir), force=args.force)
    print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else result["text"])
    return 0


def register(sub):
    cmd = sub.add_parser("explain")
    cmd.add_argument("run_id")
    cmd.add_argument("item_id")
    cmd.add_argument("--json", action="store_true")
    cmd.add_argument("--force", action="store_true")
    cmd.add_argument("--config-dir")
    cmd.add_argument("--url")
    cmd.set_defaults(func=run)
