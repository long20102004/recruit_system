"""Lệnh dòng lệnh của bước 1: `cvmatch ingest cv|jd`, `cvmatch jd status`, `cvmatch reprocess`, `cvmatch delete cv`."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path


def _load_snapshot(args):
    from cvmatch.shared.knowledge_base.snapshot import KBSnapshot

    if args.kb_dir:
        return KBSnapshot.from_dir(args.kb_dir)
    from cvmatch.shared.settings import load_settings
    from cvmatch.shared.database import connect
    from cvmatch.shared.knowledge_base.database_store import load_snapshot_db

    version = getattr(args, "kb_version", None) or load_settings(args.config_dir).ontology_version
    with connect(args.url) as db_connection:
        return load_snapshot_db(db_connection, version)  # None -> bản nạp gần nhất


def _iter_json(path: Path):
    files = sorted(path.rglob("*.json")) if path.is_dir() else [path]
    for f in files:
        try:
            yield str(f), json.loads(f.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            # file không phải JSON hợp lệ -> bước kiểm tra báo InvalidCV, ghi nhật ký 'invalid'
            yield str(f), f"JSONDecodeError: {e}"


def cmd_ingest_cv(args: argparse.Namespace) -> int:
    from cvmatch.shared.settings import load_settings
    from cvmatch.shared.database import connect
    from cvmatch.shared.ai_models import get_encoder
    from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext
    from cvmatch.stage1_prepare_documents.cv.cv_import_service import CvIngestor

    settings = load_settings(args.config_dir)
    context = CvContext.create(settings, _load_snapshot(args), ingest_ym=args.ingest_ym)
    encoder = get_encoder(settings, fake=True if args.fake_encoder else None)
    items = list(_iter_json(Path(args.path)))
    with connect(args.url) as db_connection:
        outcomes = CvIngestor(db_connection, context, encoder, batch_size=args.batch).ingest_many(items)
    for o in outcomes:
        if o.status != "ok" or args.verbose:
            print(f"{o.status:9s} {o.source} {o.cv_id or ''} {o.detail or ''}")
    print("Tổng:", dict(Counter(o.status for o in outcomes)))
    return 0 if all(o.status in ("ok", "duplicate") for o in outcomes) else 1


def cmd_delete_cv(args: argparse.Namespace) -> int:
    from cvmatch.shared.database import connect
    from cvmatch.stage1_prepare_documents.cv.cv_import_service import delete_cv

    with connect(args.url) as db_connection:
        ok = delete_cv(db_connection, args.cv_id)
    print("đã xoá" if ok else "không tìm thấy CV")
    return 0 if ok else 1


def cmd_ingest_jd(args: argparse.Namespace) -> int:
    from cvmatch.shared.settings import load_settings
    from cvmatch.shared.database import connect
    from cvmatch.shared.ai_models import get_encoder
    from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext
    from cvmatch.stage1_prepare_documents.jd.jd_pipeline import JdIngestor

    settings = load_settings(args.config_dir)
    context = CvContext.create(settings, _load_snapshot(args), hmac_key="unused-for-jd")
    encoder = get_encoder(settings, fake=True if args.fake_encoder else None)
    with connect(args.url) as db_connection:
        outcomes = JdIngestor(db_connection, context, encoder).ingest_many(list(_iter_json(Path(args.path))))
    for o in outcomes:
        warn = ", ".join(w["code"] for w in o.warnings)
        print(f"{o.status:9s} {o.source} {o.jd_id or ''} v{o.version or ''} {warn} {o.detail or ''}")
    print("Tổng:", dict(Counter(o.status for o in outcomes)))
    return 0 if all(o.status in ("ok", "unchanged") for o in outcomes) else 1


def cmd_jd_status(args: argparse.Namespace) -> int:
    from cvmatch.shared.database import connect
    from cvmatch.stage1_prepare_documents.jd.jd_pipeline import set_jd_status

    with connect(args.url) as db_connection:
        v = set_jd_status(db_connection, args.jd_id, args.status)
    print(f"{args.jd_id} v{v} -> {args.status}" if v else "không tìm thấy JD")
    return 0 if v else 1


def cmd_reprocess(args: argparse.Namespace) -> int:
    from cvmatch.web_api.matching_service import config_and_encoder
    from cvmatch.shared.database import connect
    from cvmatch.shared.ai_models import get_encoder
    from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext
    from cvmatch.stage1_prepare_documents.reprocess_all import reprocess_cvs, reprocess_jds

    settings, enc = config_and_encoder(args.config_dir, fake=True if args.fake_encoder else None)
    enc = enc or get_encoder(settings, fake=False)
    kb_snapshot = _load_snapshot(args)
    context = CvContext.create(settings, kb_snapshot)
    with connect(args.url) as db_connection:
        if args.entity == "cv":
            rep = reprocess_cvs(db_connection, context, enc, from_step=args.from_step, batch_size=args.batch, limit=args.limit)
        else:
            rep = reprocess_jds(db_connection, context, enc, limit=args.limit)
    print(f"reprocess {rep.entity} --from {rep.from_step or '-'} -> bộ phiên bản {rep.keys}")
    print(f"  cần xử lý {rep.n_candidates} · xong {rep.n_done} · lỗi {rep.n_failed} · {rep.duration_s}s")
    if rep.entity == "cv":
        print(f"  dùng lại vector cả CV: {rep.reused_doc_vectors}; tính mới {rep.embedded_texts} văn bản,"
              f" {rep.embedded_token_spans} câu (vector token)")
    for error in rep.errors[:20]:
        print("  lỗi:", error)
    print("Bản cũ giữ nguyên (match được với cấu hình cũ). Đánh giá bản mới rồi đổi active.yaml để chuyển cùng lúc CV + JD.")
    return 0 if rep.n_failed == 0 else 1


def register(sub: argparse._SubParsersAction) -> None:
    ing = sub.add_parser("ingest", help="nạp CV / JD (bước 1)")
    ings = ing.add_subparsers(dest="cmd", required=True)
    cv = ings.add_parser("cv", help="nạp CV JSON (file hoặc thư mục)")
    cv.add_argument("path")
    cv.add_argument("--kb-dir", default=None, help="thư mục bản chụp KB (mặc định: đọc từ Postgres)")
    cv.add_argument("--kb-version", default=None, help="phiên bản KB trong Postgres (mặc định: theo active.yaml hoặc bản mới nhất)")
    cv.add_argument("--batch", type=int, default=32)
    cv.add_argument("--ingest-ym", default=None, help="tháng nạp YYYY-MM (mặc định: tháng hiện tại)")
    cv.add_argument("--fake-encoder", action="store_true", help="dùng encoder giả (không cần GPU)")
    cv.add_argument("--config-dir", default=None)
    cv.add_argument("--url", default=None)
    cv.add_argument("-v", "--verbose", action="store_true")
    cv.set_defaults(func=cmd_ingest_cv)

    jd = ings.add_parser("jd", help="nạp JD JSON (file hoặc thư mục)")
    jd.add_argument("path")
    jd.add_argument("--kb-dir", default=None, help="thư mục bản chụp KB (mặc định: đọc từ Postgres)")
    jd.add_argument("--kb-version", default=None)
    jd.add_argument("--fake-encoder", action="store_true")
    jd.add_argument("--config-dir", default=None)
    jd.add_argument("--url", default=None)
    jd.set_defaults(func=cmd_ingest_jd)

    jds = sub.add_parser("jd", help="quản lý JD")
    jdss = jds.add_subparsers(dest="cmd", required=True)
    st = jdss.add_parser("status", help="đổi trạng thái JD (không tính lại vector)")
    st.add_argument("jd_id")
    st.add_argument("status", choices=["open", "draft", "closed", "expired"])
    st.add_argument("--url", default=None)
    st.set_defaults(func=cmd_jd_status)

    rp = sub.add_parser("reprocess", help="xử lý lại toàn kho khi KB / cách chuẩn hoá / model đổi (ghi song song)")
    rp.add_argument("entity", choices=["cv", "jd"])
    rp.add_argument("--from", dest="from_step", default="A5", choices=["A5", "A8", "A10"],
                    help="A5: KB mới (giữ vector) · A8: đổi chuẩn hoá / cách ghép văn bản · A10: đổi model")
    rp.add_argument("--kb-dir", default=None)
    rp.add_argument("--kb-version", default=None)
    rp.add_argument("--batch", type=int, default=32)
    rp.add_argument("--limit", type=int, default=None)
    rp.add_argument("--fake-encoder", action="store_true")
    rp.add_argument("--config-dir", default=None)
    rp.add_argument("--url", default=None)
    rp.set_defaults(func=cmd_reprocess)

    de = sub.add_parser("delete", help="xoá dữ liệu theo yêu cầu")
    des = de.add_subparsers(dest="cmd", required=True)
    dcv = des.add_parser("cv")
    dcv.add_argument("cv_id")
    dcv.add_argument("--url", default=None)
    dcv.set_defaults(func=cmd_delete_cv)
