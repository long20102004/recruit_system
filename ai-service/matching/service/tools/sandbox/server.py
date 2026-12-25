"""Trang web local để chạy thử cvmatch: dán / chọn 1 JD + vài CV, xem điểm, từng feature, từng câu, từng kỹ năng.

Chỉ để chạy trên máy phát triển. KHÔNG nằm trong image production:
- Dockerfile chỉ COPY pyproject.toml, README.md, config/, migrations/, src/;
- .dockerignore loại thêm tools/;
- pyproject chỉ đóng gói src/.

Dữ liệu nằm trong một database RIÊNG trên cùng PostgreSQL (mặc định `cvmatch_sandbox`), không dùng database chính.

Chạy (từ thư mục ai-service/matching/service, env conda `cvmatch`, PostgreSQL đang chạy):
    python tools/sandbox/server.py --fake-encoder      # nhanh, không cần GPU (điểm BERTScore không có ý nghĩa)
    python tools/sandbox/server.py                     # bge-m3 thật (CVMATCH_DEVICE=cuda|cpu)
rồi mở http://127.0.0.1:8765
"""

from __future__ import annotations

import argparse
import json
import sys
import traceback
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

SERVICE_DIR = Path(__file__).resolve().parents[2]          # ai-service/matching/service
STATIC_DIR = Path(__file__).resolve().parent / "static"
if str(SERVICE_DIR / "tools") not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR / "tools"))

# Nguon mau: (nhom hien thi, thu muc, loai). Thu muc khong ton tai thi bo qua.
SAMPLE_DIRS: list[tuple[str, Path, str]] = [
    ("fixtures/e2e", SERVICE_DIR / "tests" / "fixtures" / "e2e" / "cv", "cv"),
    ("fixtures/module1", SERVICE_DIR / "tests" / "fixtures" / "module1", "cv"),
    ("fixtures/cv", SERVICE_DIR / "tests" / "fixtures" / "cv", "cv"),
    ("demo", SERVICE_DIR / "data" / "demo" / "cv", "cv"),
    ("fixtures/e2e", SERVICE_DIR / "tests" / "fixtures" / "e2e" / "jd", "jd"),
    ("fixtures/jd", SERVICE_DIR / "tests" / "fixtures" / "jd", "jd"),
    ("demo", SERVICE_DIR / "data" / "demo" / "jd", "jd"),
]


def list_samples() -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {"cv": [], "jd": []}
    for group, d, kind in SAMPLE_DIRS:
        if d.is_dir():
            for f in sorted(d.glob("*.json")):
                out[kind].append({"id": f"{kind}:{group}:{f.name}", "group": group, "name": f.name})
    return out


def read_sample(sample_id: str) -> Any:
    kind, group, name = sample_id.split(":", 2)
    for g, d, k in SAMPLE_DIRS:
        if g == group and k == kind:
            f = (d / name).resolve()
            if f.parent == d.resolve() and f.suffix == ".json" and f.is_file():   # chan ../
                return json.loads(f.read_text(encoding="utf-8"))
    raise FileNotFoundError(sample_id)


# Model cua body /api/run o cap module: FastAPI can phan giai duoc chu thich kieu (file dung
# `from __future__ import annotations`, lop dinh nghia trong ham se bi hieu nham la query param).
class CvIn(BaseModel):
    label: str = Field(min_length=1, max_length=60)
    data: dict


class RunIn(BaseModel):
    jd: dict
    cvs: list[CvIn] = Field(min_length=1, max_length=20)
    ref_ym: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}$")


# --------------------------------------------------------------------------- DB + Services


def sandbox_db_url(base_url: str, name: str, *, fresh: bool) -> str:
    import psycopg
    from psycopg.conninfo import conninfo_to_dict, make_conninfo

    params = conninfo_to_dict(base_url)
    if name == params.get("dbname"):
        raise SystemExit(f"--db-name '{name}' trung database chinh trong CVMATCH_DB_URL: chon ten khac")
    with psycopg.connect(base_url, autocommit=True) as db_connection:
        exists = db_connection.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone() is not None
        if exists and fresh:
            db_connection.execute(f'DROP DATABASE "{name}" WITH (FORCE)')
            exists = False
        if not exists:
            db_connection.execute(f'CREATE DATABASE "{name}"')
            print(f"[sandbox] da tao database {name}")
    params["dbname"] = name
    return make_conninfo(**params)


def build_services(args):
    from cvmatch.web_api.matching_service import MatchingService, config_and_encoder
    from cvmatch.shared.settings import load_settings
    from cvmatch.shared.database import connect, db_url, migrate
    from cvmatch.shared.knowledge_base.database_store import import_snapshot, list_versions, read_snapshot_dir

    url = sandbox_db_url(args.base_url or db_url(), args.db_name, fresh=args.fresh)
    migrate(url)
    kb_dir = Path(args.kb_dir) if args.kb_dir else None
    if kb_dir is None:
        version = load_settings().ontology_version
        if not version:
            raise SystemExit("config/active.yaml chua dat ontology_version: truyen --kb-dir")
        kb_dir = SERVICE_DIR.parent / "kb-builder" / "out" / "snapshot" / version
    if not (kb_dir / "manifest.json").is_file():
        raise SystemExit(f"Khong thay KB snapshot o {kb_dir}: truyen --kb-dir")
    version = read_snapshot_dir(kb_dir)[0]["ontology_version"]
    with connect(url) as db_connection:
        if version not in {r["ontology_version"] for r in list_versions(db_connection)}:
            print(f"[sandbox] nap KB {version} ...")
            import_snapshot(db_connection, kb_dir)
    settings, enc = config_and_encoder(fake=args.fake_encoder, overrides={"ontology_version": version})
    print(f"[sandbox] khoi tao Services (encoder: {'FakeEncoder' if args.fake_encoder else 'bge-m3 that'}) ...")
    svc = MatchingService(settings, url=url, encoder=enc, hmac_key="sandbox-local-key")
    return svc, url, kb_dir


def create_app(svc, info: dict):
    from fastapi import FastAPI, HTTPException
    from fastapi.encoders import jsonable_encoder
    from fastapi.responses import FileResponse
    from fastapi.staticfiles import StaticFiles

    from cvmatch.stage3_score_and_rank.feature_list import FEATURES_F
    from sandbox.compare import run_compare

    app = FastAPI(title="cvmatch sandbox (local)", docs_url="/docs")
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/")
    def index():
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/api/info")
    def api_info():
        settings = svc.settings
        return jsonable_encoder({**info, "versions": settings.versions.model_dump(), "config_files": dict(settings.files),
                                 "features_enabled": list(FEATURES_F),
                                 "model_rev": settings.rerank.ranker.model_rev, "bands": settings.rerank.bands.model_dump(),
                                 "encoder": svc.encoder.key(), "n_cv_in_db": svc.health()["n_cv"]})

    @app.get("/api/samples")
    def api_samples():
        return list_samples()

    @app.get("/api/sample")
    def api_sample(id: str):  # noqa: A002
        try:
            return read_sample(id)
        except (FileNotFoundError, ValueError) as e:
            raise HTTPException(404, f"Không có mẫu {id}") from e

    @app.post("/api/run")
    def api_run(req: RunIn):
        try:
            out = run_compare(svc, req.jd, [(c.label, c.data) for c in req.cvs], reference_month=req.ref_ym)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        except Exception as e:  # noqa: BLE001 - cong cu local: tra nguyen loi de debug
            traceback.print_exc()
            raise HTTPException(500, f"{type(e).__name__}: {e}") from e
        return jsonable_encoder(out)

    return app


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description="Trang web local chay thu cvmatch (khong dung cho production)")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--fake-encoder", action="store_true", help="khong nap bge-m3 (nhanh, B4 vo nghia)")
    p.add_argument("--kb-dir", help="thu muc KB snapshot (mac dinh theo ontology_version cua config/active.yaml)")
    p.add_argument("--db-name", default="cvmatch_sandbox", help="database rieng cua sandbox")
    p.add_argument("--base-url", help="Postgres goc (mac dinh CVMATCH_DB_URL)")
    p.add_argument("--fresh", action="store_true", help="xoa database sandbox va tao lai")
    args = p.parse_args(argv)

    import uvicorn

    svc, url, kb_dir = build_services(args)
    info = {"db": args.db_name, "kb_dir": str(kb_dir), "fake_encoder": args.fake_encoder}
    try:
        print(f"[sandbox] mo http://{args.host}:{args.port}")
        uvicorn.run(create_app(svc, info), host=args.host, port=args.port, log_level="warning")
    finally:
        svc.close()


if __name__ == "__main__":
    main()
