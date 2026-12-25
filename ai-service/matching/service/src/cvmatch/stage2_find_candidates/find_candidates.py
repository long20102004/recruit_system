"""Bước 2: từ cả kho, tìm nhanh vài trăm ứng viên đáng chấm kỹ (hoặc vài JD đáng gợi ý cho một CV).

Chấm kỹ (bước 3) tốn thời gian, nên không chấm cả kho. Bước này dùng 3 "nhánh" tìm kiếm rẻ, chạy thẳng trong
PostgreSQL, rồi gộp kết quả:

    step1_eligibility_filter  điều kiện loại cứng: CV đang hoạt động, cùng bộ phiên bản, đúng địa điểm, đủ số năm...
    step2_branch_role         nhánh Role: kinh nghiệm đúng nhóm nghề (dùng bảng cv_role_fit tính sẵn ở bước 1)
    step2_branch_skills       nhánh Skill: phủ được bao nhiêu nhóm kỹ năng của JD
    step2_branch_semantic     nhánh Semantic: vector CV gần vector JD (cosine)
    step3_merge_branches      gộp 3 danh sách bằng RRF, lấy K ứng viên đầu

Hai chiều dùng chung hàm `run_retrieval` ở file này:
    cvs_for_job.py   JD -> CV (HR tìm ứng viên)
    jobs_for_cv.py   CV -> JD (gợi ý việc làm cho ứng viên)

Kích thước: `K` = số kết quả giữ lại sau khi gộp (đưa sang bước 3), `L` = số kết quả mỗi nhánh lấy ra trước khi gộp.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from functools import partial
from threading import Lock
from time import perf_counter
from uuid import uuid4

from psycopg import Connection, sql
from psycopg.pq import TransactionStatus
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from cvmatch.shared.database import insert_rows
from cvmatch.stage2_find_candidates import step2_branch_semantic as branch_semantic
from cvmatch.stage2_find_candidates.step1_eligibility_filter import VERSION_KEYS
from cvmatch.stage2_find_candidates.step3_merge_branches import BRANCHES, append_unscored, fuse_with_backfill


class QueryNotFound(LookupError):
    """Không có JD / CV được hỏi."""


class QueryNotReady(ValueError):
    """JD / CV được hỏi chưa xử lý theo bộ phiên bản đang dùng (cần xử lý lại)."""


__all__ = ["RetrievalResult", "retrieve_jd_to_cvs", "retrieve_cv_to_jds"]


@dataclass
class RetrievalResult:
    candidates: list[dict]             # mỗi dòng: item_id, final_rank, rrf, rank_<nhánh>, score_<nhánh>
    branch_stats: dict[str, dict]      # mỗi nhánh: số dòng, có bị bỏ qua không, thời gian
    config_hash: str
    warnings: list[dict]
    run_id: str | None                 # None khi không lưu kết quả
    n_pool: int                        # số CV / JD qua được điều kiện loại cứng
    query_version: int


# Khoá để hai request không mỗi bên giữ một phần pool kết nối rồi chờ nhau mãi (deadlock)
_POOL_CHECKOUT = Lock()


@contextmanager
def _connections(conn_or_pool, bypass):
    """Lấy kết nối: một kết nối có sẵn, hoặc 3 kết nối từ pool để chạy 3 nhánh song song."""
    if isinstance(conn_or_pool, Connection):
        yield [conn_or_pool]
        return
    size = 1 if bypass or conn_or_pool.max_size < 3 else 3
    with ExitStack() as stack:
        with _POOL_CHECKOUT:       # lấy đủ 3 kết nối một lượt
            connections = [stack.enter_context(conn_or_pool.connection()) for _ in range(size)]
        yield connections


def _measure(cur, branch, scope, limit):
    """Chạy một nhánh, đo thời gian -> (các dòng, thống kê)."""
    start = perf_counter()
    rows, reason = branch(cur, scope, limit)
    return rows, {"rows": len(rows), "skipped": reason is not None, "reason": reason,
                  "ms": (perf_counter() - start) * 1000}


def _from_snapshot(db_connection, snapshot_id, branch, scope, limit):
    """Chạy một nhánh trên kết nối phụ, nhìn ĐÚNG cùng dữ liệu với kết nối chính (PostgreSQL snapshot)."""
    with db_connection.transaction(), db_connection.cursor(row_factory=dict_row) as cur:
        cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        cur.execute(sql.SQL("SET TRANSACTION SNAPSHOT {}").format(sql.Literal(snapshot_id)))
        return _measure(cur, branch, scope, limit)


def _branches(cur, workers, branches, scope, limit):
    """Chạy 3 nhánh: tuần tự nếu chỉ có một kết nối, song song nếu có thêm 2 kết nối phụ.

    Chạy song song mà vẫn đúng: kết nối chính "xuất" snapshot dữ liệu hiện tại, hai kết nối phụ dùng lại đúng snapshot
    đó, nên cả 3 nhánh thấy cùng một trạng thái database dù có CV mới được ghi giữa chừng.
    """
    if not workers:
        return {name: _measure(cur, branch, scope, limit) for name, branch in branches.items()}

    snapshot_id = cur.execute("SELECT pg_export_snapshot() AS id").fetchone()["id"]
    with ThreadPoolExecutor(max_workers=2) as executor:
        role, skill = [
            executor.submit(_from_snapshot, db_connection, snapshot_id, branches[name], scope, limit)
            for db_connection, name in zip(workers, ("role", "skill"))
        ]
        semantic = _measure(cur, branches["sem"], scope, limit)
        return {"role": role.result(), "skill": skill.result(), "sem": semantic}


def _persist(cur, settings, result, mode, query_id, query_version, versions, limit, n_pool):
    """Lưu lượt tìm kiếm (bảng match_run) và danh sách ứng viên (retrieval_candidate) để bước 3 / giải thích đọc lại."""
    direction = "cv_to_jd" if mode == "cv_to_jd" else "jd_to_cv"
    config_json = {**settings.to_json_dict(), "mode": mode, "branch_stats": result.branch_stats}
    insert_rows(cur, "match_run",
                ("run_id", "direction", "query_id", "query_version", "config_json", "config_hash",
                 "k", "n_pool", "warnings", *VERSION_KEYS),
                [(result.run_id, direction, str(query_id), query_version, Jsonb(config_json),
                  result.config_hash, limit, n_pool, Jsonb(result.warnings), *versions)])
    columns = ("item_id", "final_rank", "rrf", *(f"rank_{b}" for b in BRANCHES),
               *(f"score_{b}" for b in BRANCHES))
    insert_rows(cur, "retrieval_candidate", ("run_id", *columns),
                [(result.run_id, *(row[col] for col in columns)) for row in result.candidates])


def run_retrieval(conn_or_pool, settings, snapshot, query_id, mode, prepare, *, K, bypass, persist, views):
    """Phần chung của hai chiều tìm kiếm.

    `prepare(cur, config)` (do cvs_for_job / jobs_for_cv cung cấp) đọc JD / CV được hỏi và trả về
    (dòng truy vấn, điều kiện loại cứng, hàm nhánh Role, hàm nhánh Skill, lý do chặn hoặc None, mã không tìm thấy).
    `bypass=True`: nhóm ứng viên nhỏ (đã nộp đơn) -> không cần tìm, đưa hết sang bước 3.
    """
    config = settings.retrieve
    size = getattr(config.modes, mode)
    limit = size.K if K is None else K
    if limit < 1:
        raise ValueError("K phai lon hon 0")

    warnings = [{"code": "views_ignored"}] if views is not None else []
    with _connections(conn_or_pool, bypass) as (db_connection, *workers):
        owns_transaction = db_connection.info.transaction_status == TransactionStatus.IDLE
        with db_connection.transaction(), db_connection.cursor(row_factory=dict_row) as cur:
            if owns_transaction:
                cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            query, scope, role, skill, blocked, unknown = prepare(cur, config)
            if unknown:
                key = "jd_ids" if mode == "cv_to_jd" else "cv_ids"
                warnings.append({"code": "include_unknown", key: sorted(unknown)})
            versions = tuple(query[key] for key in VERSION_KEYS)
            if versions != (snapshot.ontology_version, settings.prep.version, settings.models.embed.key):
                raise QueryNotReady("ban ghi truy van khac bo phien ban dang dung")
            cte, params = scope
            n_pool = 0 if blocked else cur.execute(
                cte + " SELECT count(*) AS n FROM eligible", params
            ).fetchone()["n"]

            if mode == "cv_to_jd" and not n_pool:
                warnings.append({"code": blocked or "no_open_jd"})
            reason = blocked or ("applicant_bypass" if bypass else ("empty_pool" if not n_pool else None))
            if reason:
                candidates = []
                stats = {b: {"rows": 0, "skipped": True, "reason": reason, "ms": 0.0} for b in BRANCHES}
            else:
                semantic = partial(branch_semantic.search, dense=query["dense"], settings=config.semantic,
                                   reverse=mode == "cv_to_jd", n_pool=n_pool)
                measured = _branches(cur, workers, {"role": role, "skill": skill, "sem": semantic}, scope, size.L)
                rows = {b: data[0] for b, data in measured.items()}
                stats = {b: data[1] for b, data in measured.items()}

                def fill_semantic():
                    """Gộp xong mà thiếu ứng viên: lấy thêm từ nhánh semantic (tối đa L_max)."""
                    if stats["sem"]["skipped"] or size.L >= config.backfill.L_max:
                        return rows["sem"]
                    extended, timing = _measure(cur, semantic, scope, config.backfill.L_max)
                    stats["sem"].update(rows=len(extended), ms=stats["sem"]["ms"] + timing["ms"],
                                        initial_rows=len(rows["sem"]), backfill=True)
                    return extended

                candidates = fuse_with_backfill(rows, limit, n_pool, fill_semantic,
                                                k=config.fusion.k, weights=config.fusion.weights)
            # Nhóm nhỏ (bỏ qua tìm kiếm, hoặc ít hơn K): đưa nốt mọi CV còn lại sang bước 3, không nhánh nào xếp hạng
            if (bypass or n_pool <= limit) and len(candidates) < n_pool:
                ids = cur.execute(cte + " SELECT item_id FROM eligible", params).fetchall()
                append_unscored(candidates, (row["item_id"] for row in ids))
            if len(candidates) < min(n_pool, limit):
                warnings.append({"code": "insufficient_branch_coverage"})

            result = RetrievalResult(candidates, stats, settings.config_hash(), warnings,
                                     str(uuid4()) if persist else None, n_pool, query["version"])
            if persist:
                _persist(cur, settings, result, mode, query_id, query["version"], versions,
                         len(candidates) if bypass else limit, n_pool)
            return result


# import ở cuối file vì hai file này import ngược lại `run_retrieval` từ đây
from cvmatch.stage2_find_candidates.jobs_for_cv import retrieve_cv_to_jds  # noqa: E402
from cvmatch.stage2_find_candidates.cvs_for_job import retrieve_jd_to_cvs  # noqa: E402
