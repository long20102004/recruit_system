"""HTTP API mà backend Java gọi. Đây là điểm vào khi đọc code theo một request.

Chạy: `cvmatch api serve` (hoặc `cvmatch api prod` trong container). Lúc khởi động, cấu hình, knowledge base và model
được nạp MỘT lần (xem `matching_service.py`). Tài liệu API: `/openapi.json`, trang thử: `/docs`.

Mỗi route chỉ đọc request, gọi một hàm của `MatchingService` rồi đóng gói câu trả lời:
    POST /cv, /cv/batch, PATCH /cv/{id}, DELETE /cv/{id}   -> bước 1 (CV)
    POST /jd, GET /jd/{id}/criteria, PATCH /jd/{id}/status -> bước 1 (JD)
    POST /match/jd/{id}                                    -> bước 2 + 3 (tìm và chấm ứng viên cho JD)
    POST /match/cv/{id}, POST /match/cv:preview            -> bước 2 + 3 chiều ngược (gợi ý việc làm)
    GET /match/{run_id}/cv/{cv_id}/explain, .../jd/{jd_id}/explain -> bước 4 (giải thích)
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import asynccontextmanager
from typing import Any

import hmac
import os

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from cvmatch.web_api import request_and_response as S
from cvmatch.web_api.background_jobs import JobRegistry
from cvmatch.web_api.json_logging import log_event, setup_json_logging
from cvmatch.web_api.matching_service import MatchingService, config_and_encoder
from cvmatch.stage4_explain.safety_checks import ExplainCheckError
from cvmatch.stage2_find_candidates.find_candidates import QueryNotFound, QueryNotReady

_ERR = {404: {"model": S.ErrorOut}, 409: {"model": S.ErrorOut}}


def default_services() -> MatchingService:
    """Tạo dịch vụ theo biến môi trường (dùng khi chạy thật)."""
    settings, enc = config_and_encoder()
    return MatchingService(settings, encoder=enc)


def _cv_result(o) -> dict:
    return {"source": o.source, "status": o.status, "cv_id": o.cv_id, "version": o.version, "flags": o.flags,
            "detail": o.detail}


def _cv_response(o) -> JSONResponse:
    code = {"invalid": 422, "failed": 500}.get(o.status, 200)
    return JSONResponse(S.CvIngestResult(**_cv_result(o)).model_dump(mode="json"), status_code=code)


def _jd_response(o) -> JSONResponse:
    code = {"invalid": 422, "failed": 500}.get(o.status, 200)
    body = S.JdIngestResult(source=o.source, status=o.status, jd_id=o.jd_id, version=o.version,
                            warnings=o.warnings, detail=o.detail)
    return JSONResponse(body.model_dump(mode="json"), status_code=code)


def _match_out(m) -> dict:
    return S.MatchOut(run_id=m.run_id, retrieve_run_id=m.retrieve_run_id, jd_id=m.jd_id, jd_version=m.jd_version,
                      n_pool=m.n_pool, items=m.items, warnings=m.warnings, timings=m.timings, degraded=m.degraded).model_dump(mode="json")


TOKEN_HEADER = "X-Service-Token"
OPEN_PATHS = {"/health"}


def service_token(token: str | None = None, env: str | None = None) -> str | None:
    """Mã bí mật giữa backend Java và API. Chạy `CVMATCH_ENV=prod` mà không có mã -> báo lỗi ngay khi tạo app."""
    token = token if token is not None else (os.environ.get("CVMATCH_SERVICE_TOKEN") or None)
    env = env or os.environ.get("CVMATCH_ENV", "dev")
    if env == "prod" and not token:
        raise RuntimeError("CVMATCH_ENV=prod can CVMATCH_SERVICE_TOKEN")
    return token


def create_app(services: MatchingService | Callable[[], MatchingService] | None = None, *, token: str | None = None,
               env: str | None = None) -> FastAPI:
    """Tạo ứng dụng FastAPI.

    `services`: đối tượng có sẵn (test; app KHÔNG đóng nó), hàm tạo, hoặc None (tạo theo biến môi trường).
    `token` (mặc định biến `CVMATCH_SERVICE_TOKEN`): có -> mọi request trừ `/health` phải gửi header
    `X-Service-Token` đúng (kể cả `/docs`, `/openapi.json`). Không có -> chỉ dùng khi phát triển.
    """
    expected = service_token(token, env)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        """Chạy một lần lúc khởi động (nạp dịch vụ) và lúc tắt (dừng việc chạy nền)."""
        setup_json_logging(stream=True)
        own = not isinstance(services, MatchingService)
        svc = services if isinstance(services, MatchingService) else (services or default_services)()
        app.state.svc, app.state.jobs = svc, JobRegistry()
        log_event("api_start", **{k: v for k, v in svc.settings.versions.model_dump().items()})
        svc.prewarm()
        try:
            yield
        finally:
            app.state.jobs.shutdown()
            if own:
                svc.close()

    app = FastAPI(title="cvmatch", version="0.1.0", lifespan=lifespan,
                  description="Match CV ↔ JD (Tầng 0–3). Luồng: POST /cv, POST /jd → POST /match/jd/{jd_id} → "
                              "GET /match/{run_id}/cv/{cv_id}/explain.")

    if expected:
        @app.middleware("http")
        async def _auth(request: Request, call_next):
            if request.url.path not in OPEN_PATHS:
                got = request.headers.get(TOKEN_HEADER, "")
                # compare_digest so sánh trong thời gian cố định, không lộ mã qua thời gian phản hồi
                if not hmac.compare_digest(got.encode("utf-8"), expected.encode("utf-8")):
                    return JSONResponse({"detail": f"thieu hoac sai {TOKEN_HEADER}"}, status_code=401)
            return await call_next(request)

    def svc(req: Request) -> MatchingService:
        return req.app.state.svc

    @app.exception_handler(QueryNotFound)
    async def _not_found(_: Request, e: QueryNotFound):
        return JSONResponse({"detail": str(e)}, status_code=404)

    @app.exception_handler(QueryNotReady)
    async def _not_ready(_: Request, e: QueryNotReady):
        return JSONResponse({"detail": str(e)}, status_code=409)

    @app.exception_handler(ExplainCheckError)
    async def _explain_check(_: Request, e: ExplainCheckError):
        log_event("explain_check_error", problems=getattr(e, "problems", str(e)))
        return JSONResponse({"detail": f"Explain kiem tra khong qua (bug mau): {e}"}, status_code=500)

    # ------------------------------------------------------------- Tang 0

    @app.post("/cv", response_model=S.CvIngestResult, tags=["cv"],
              responses={422: {"model": S.CvIngestResult}, 500: {"model": S.CvIngestResult}})
    def post_cv(request: Request, cv: dict[str, Any] = Body(..., description="CV JSON (dau ra Module 1)")):
        """Nạp MỘT CV (chờ xong mới trả lời). CV trùng -> `duplicate` kèm cv_id đã có."""
        return _cv_response(svc(request).ingest_cv(cv))

    @app.post("/cv/batch", tags=["cv"], responses={200: {"model": S.CvBatchOut}, 202: {"model": S.JobOut}})
    def post_cv_batch(request: Request, body: S.CvBatchIn):
        """Nạp CV theo lô. `background=true` (mặc định) -> trả 202 + mã việc; kết quả xem ở `GET /jobs/{id}`."""
        s = svc(request)
        items = [(f"batch[{i}]", cv) for i, cv in enumerate(body.items)]
        run = lambda: {"results": [_cv_result(o) for o in s.ingest_cvs(items)]}  # noqa: E731
        if body.background:
            return JSONResponse(request.app.state.jobs.submit("ingest_cv_batch", run), status_code=202)
        return run()

    @app.patch("/cv/{cv_id}", response_model=S.CvPatchOut, tags=["cv"], responses=_ERR)
    def patch_cv(request: Request, cv_id: str, body: S.CvPatchIn):
        """Ứng viên bật / tắt nhận gợi ý việc làm (áp cho mọi phiên bản CV của cùng người)."""
        ids = svc(request).set_recommendable(cv_id, body.recommendable)
        if ids is None:
            raise HTTPException(404, f"khong co CV {cv_id}")
        return {"cv_id": cv_id, "recommendable": body.recommendable, "cv_ids": ids}

    @app.delete("/cv/{cv_id}", response_model=S.CvDeleteOut, tags=["cv"], responses=_ERR)
    def del_cv(request: Request, cv_id: str):
        if not svc(request).delete_cv(cv_id):
            raise HTTPException(404, f"khong co CV {cv_id}")
        return {"cv_id": cv_id, "deleted": True}

    @app.post("/jd", response_model=S.JdIngestResult, tags=["jd"],
              responses={422: {"model": S.JdIngestResult}, 500: {"model": S.JdIngestResult}})
    def post_jd(request: Request, jd: dict[str, Any] = Body(..., description="JD JSON (dau ra Module 1)")):
        """Nạp JD. Nội dung không đổi so với bản mới nhất -> `unchanged` (giữ phiên bản)."""
        return _jd_response(svc(request).ingest_jd(jd))

    @app.get("/jd/{jd_id}/criteria", response_model=S.JdCriteriaOut, tags=["jd"], responses=_ERR)
    def get_jd_criteria(request: Request, jd_id: str):
        """Các tiêu chí đã tách của bản JD mới nhất."""
        return svc(request).jd_criteria(jd_id)

    @app.patch("/jd/{jd_id}/status", response_model=S.JdStatusOut, tags=["jd"], responses=_ERR)
    def patch_jd_status(request: Request, jd_id: str, body: S.JdStatusIn):
        v = svc(request).set_jd_status(jd_id, body.status)
        if v is None:
            raise HTTPException(404, f"khong co JD {jd_id}")
        return {"jd_id": jd_id, "version": v, "status": body.status}

    # ------------------------------------------------------------- Tang 1-3

    @app.post("/match/jd/{jd_id}", tags=["match"], responses={200: {"model": S.MatchOut}, 202: {"model": S.JobOut},
                                                               **_ERR})
    def match_jd(request: Request, jd_id: str, body: S.MatchIn | None = None):
        """Tìm K ứng viên (bước 2) rồi chấm, trả N ứng viên đầu (bước 3). `background=true` -> 202 + mã việc."""
        body = body or S.MatchIn()
        s = svc(request)
        hf = body.hard_filters.model_dump(exclude_none=True) if body.hard_filters else None
        if hf is not None and not (hf.get("location") or hf.get("min_years") is not None):
            hf = None
        run = lambda: _match_out(s.match_jd(jd_id, K=body.K, N=body.N, hard_filters=hf,  # noqa: E731
                                            exclude_cv_ids=body.exclude_cv_ids, views=body.views,
                                            reference_month=body.ref_ym, include_cv_ids=body.include_cv_ids,
                                            only_recommendable=body.only_recommendable, min_score=body.min_score,
                                            critical_criteria=body.critical_criteria))
        if body.background:
            return JSONResponse(request.app.state.jobs.submit("match_jd", run), status_code=202)
        return run()

    @app.get("/match/{run_id}/cv/{cv_id}/explain", response_model=S.ExplainOut, tags=["match"], responses=_ERR)
    def get_explain(request: Request, run_id: str, cv_id: str, force: bool = False):
        """Lời giải thích cho HR về một ứng viên (dựng khi được hỏi, có lưu đệm)."""
        return svc(request).explain(run_id, cv_id, force=force, direction="jd_to_cv")

    # ------------------------------------------------------------- Luong D (CV -> JD, cho ung vien)

    @app.post("/match/cv:preview", response_model=S.PreviewOut, tags=["match-cv"])
    def match_cv_preview(request: Request, body: S.PreviewIn):
        """Xem trước với CV tạm: nạp, gợi ý việc làm và giải thích ngay; KHÔNG lưu CV (mọi thứ được rollback)."""
        hf = body.hard_filters.model_dump(exclude_none=True) if body.hard_filters else None
        out = svc(request).preview_cv(body.cv, N=body.N, hard_filters=hf or None, reference_month=body.ref_ym,
                                      n_explain=body.n_explain)
        code = {"invalid": 422, "failed": 500}.get(out["status"], 200)
        return JSONResponse(S.PreviewOut(**out).model_dump(mode="json"), status_code=code)

    @app.post("/match/cv/{cv_id}", tags=["match-cv"], responses={200: {"model": S.MatchCvOut},
                                                                 202: {"model": S.JobOut}, **_ERR})
    def match_cv(request: Request, cv_id: str, body: S.MatchCvIn | None = None):
        """Gợi ý N JD đang mở cho một CV đã có trong kho (kiểm lại trạng thái JD lúc trả)."""
        body = body or S.MatchCvIn()
        s = svc(request)
        hf = body.hard_filters.model_dump(exclude_none=True) if body.hard_filters else None

        def run():
            m = s.match_cv(cv_id, K=body.K, N=body.N, hard_filters=hf or None, exclude_jd_ids=body.exclude_jd_ids,
                           views=body.views, reference_month=body.ref_ym, include_jd_ids=body.include_jd_ids)
            return S.MatchCvOut(run_id=m.run_id, retrieve_run_id=m.retrieve_run_id, cv_id=cv_id, n_pool=m.n_pool,
                                items=m.items, warnings=m.warnings, timings=m.timings, degraded=m.degraded).model_dump(mode="json")

        if body.background:
            return JSONResponse(request.app.state.jobs.submit("match_cv", run), status_code=202)
        return run()

    @app.get("/match/{run_id}/jd/{jd_id}/explain", response_model=S.ExplainOut, tags=["match-cv"], responses=_ERR)
    def get_explain_candidate(request: Request, run_id: str, jd_id: str, force: bool = False):
        """Lời giải thích cho ứng viên: không có điểm số, dạng "CV của bạn chưa thể hiện ..."."""
        return svc(request).explain(run_id, jd_id, force=force, direction="cv_to_jd")

    # ------------------------------------------------------------- khac

    @app.get("/jobs/{job_id}", response_model=S.JobOut, tags=["jobs"], responses=_ERR)
    def get_job(request: Request, job_id: str):
        j = request.app.state.jobs.get(job_id)
        if j is None:
            raise HTTPException(404, f"khong co job {job_id}")
        return j

    @app.get("/health", response_model=S.HealthOut, tags=["health"], responses={503: {"model": S.HealthOut}})
    def health(request: Request):
        h = svc(request).health()
        if h["status"] != "ok":
            return JSONResponse(S.HealthOut(**h).model_dump(mode="json"), status_code=503)
        return h

    return app


app = create_app()  # để chạy: uvicorn cvmatch.web_api.app:app (cấu hình đọc từ biến môi trường)
