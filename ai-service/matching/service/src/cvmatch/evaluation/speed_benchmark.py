"""Đo thời gian hai lượt match liên tiếp trên cùng danh sách ứng viên (dùng vector token lưu sẵn)."""

from __future__ import annotations

import random
import time
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from pathlib import Path


@dataclass
class BenchRow:
    flow: str
    n: int
    run: str          # first | repeat
    retrieve_s: float
    rerank_s: float
    bertscore_s: float
    total_s: float


def run_bench(svc, *, sizes: list[int], jd_id: str | None = None, seed: int = 0) -> list[BenchRow]:
    rng = random.Random(seed)
    with svc.connect() as db_connection:
        cvs = [str(r["cv_id"]) for r in db_connection.execute(
            "SELECT cv_id FROM cv WHERE is_latest AND status = 'active' AND ontology_version = %s"
            " AND pipeline_version = %s AND embed_model = %s ORDER BY cv_id",
            (svc.settings.ontology_version, svc.settings.prep.version, svc.encoder.key()))]
        jds = [r["jd_id"] for r in db_connection.execute(
            "SELECT DISTINCT jd_id FROM jd WHERE is_latest AND status = 'open' AND ontology_version = %s"
            " AND pipeline_version = %s ORDER BY jd_id", (svc.settings.ontology_version, svc.settings.prep.version))]
    if not cvs or not jds:
        raise RuntimeError("DB khong co CV / JD cua bo khoa phien ban dang dung (can reprocess?)")
    jd_id = jd_id or jds[0]
    rows: list[BenchRow] = []
    used: set[str] = set()
    for n in sizes:
        n = min(n, len(cvs))
        fresh = [c for c in cvs if c not in used] or cvs
        pool = rng.sample(fresh, min(n, len(fresh))) if len(fresh) >= n else rng.sample(cvs, n)
        used.update(pool)
        for run in ("first", "repeat"):
            t0 = time.perf_counter()
            out = svc.match_jd(jd_id, K=n, N=n, include_cv_ids=pool)
            rows.append(BenchRow("jd_to_cv", n, run, out.timings["retrieve_s"], out.timings["rerank_s"],
                                 out.timings.get("rerank.bertscore", 0.0), time.perf_counter() - t0))
    cv = rng.choice(cvs)
    for run in ("first", "repeat"):
        t0 = time.perf_counter()
        out = svc.match_cv(cv, K=len(jds), N=len(jds))
        rows.append(BenchRow("cv_to_jd", len(jds), run, out.timings["retrieve_s"], out.timings["rerank_s"],
                             out.timings.get("rerank.bertscore", 0.0), time.perf_counter() - t0))
    return rows


def to_markdown(rows: list[BenchRow], *, device: str, threads: int, n_cv: int) -> str:
    out = [f"# Đo thời gian match theo cỡ pool (S05)\n",
           f"- Thiết bị: `{device}`, {threads} luồng torch · kho: {n_cv} CV · rerank toàn bộ pool (K = N = n)",
           "- `first`: lần đầu với pool · `repeat`: chạy lại ngay, dùng cùng kho token\n",
           "| Luồng | n | Lần | Retrieve (s) | Rerank (s) | trong đó BERTScore (s) | Tổng (s) | ms / ứng viên |",
           "| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |"]
    for r in rows:
        out.append(f"| {r.flow} | {r.n} | {r.run} | {r.retrieve_s:.3f} | {r.rerank_s:.3f} | {r.bertscore_s:.3f} | "
                   f"{r.total_s:.3f} | {1000 * r.total_s / max(r.n, 1):.1f} |")
    return "\n".join(out) + "\n"


def run_m11(args):
    import json
    import os

    import numpy as np
    import torch
    from cvmatch.shared.settings import load_settings
    from cvmatch.shared.database import DEFAULT_DB_URL, connect
    from cvmatch.shared.knowledge_base.database_store import load_snapshot_db
    from cvmatch.evaluation.evaluate_retrieval import test_jds
    from cvmatch.stage3_score_and_rank.rank_candidates import rerank_jd_to_cvs
    from cvmatch.stage2_find_candidates.find_candidates import retrieve_jd_to_cvs

    if not args.url or not args.data_dir or args.samples < 1 or args.fake_encoder:
        raise ValueError("--m11 requires --url, --data-dir, positive --samples and stored real vectors")
    torch.set_num_threads(args.threads or 4)
    settings = load_settings(args.config_dir)
    with connect(args.kb_url or DEFAULT_DB_URL) as db_connection:
        snapshot = load_snapshot_db(db_connection, settings.ontology_version)
    split = json.loads((Path(args.data_dir) / "split.json").read_text(encoding="utf-8"))
    randomizer = random.Random(42)
    with connect(args.url) as db_connection, benchmark_pool(args.url) as pool:
        locked = test_jds(split)
        jd_ids = [r["jd_id"] for r in db_connection.execute("""
            SELECT jd_id FROM jd WHERE is_latest AND coalesce(raw_json->>'source_id', jd_id) = ANY(%s)
            ORDER BY jd_id
        """, (list(locked),))]
        if len(jd_ids) != len(locked) or args.samples > len(jd_ids):
            raise ValueError("Missing locked JDs or --samples exceeds the test set size")
        jd_ids = randomizer.sample(jd_ids, args.samples)
        cvs = [r["cv_id"] for r in db_connection.execute("""
            SELECT cv_id::text FROM cv WHERE is_latest AND raw_json->>'source_id' IS NOT NULL ORDER BY cv_id
        """)]
        storage = db_connection.execute("""
            SELECT pg_total_relation_size('cv_span_tokens') AS bytes,
                   count(*) AS blocks, count(DISTINCT cv_id) AS cvs, max(c.relpersistence::text) AS persistence
            FROM cv_span_tokens
            CROSS JOIN pg_class c WHERE c.oid='cv_span_tokens'::regclass
        """).fetchone()
        count = db_connection.execute("SELECT count(*) AS n FROM cv WHERE is_latest AND status='active'").fetchone()["n"]
        if count != 300_000:
            raise ValueError(f"--m11 expects 300,000 active CVs, found {count:,}")
        if storage["cvs"] < count * .9:
            raise ValueError("--m11 expects a fully populated representative token store")

        def retrieval(backend, jd):
            start = time.perf_counter()
            result = retrieve_jd_to_cvs(backend, settings, snapshot, jd, K=200, persist=False)
            if result.n_pool != count or len(result.candidates) != 200:
                raise ValueError(f"Incomplete retrieval for {jd}: {result.n_pool}/{len(result.candidates)}")
            return (time.perf_counter() - start,
                    {k: None if v["skipped"] else v["ms"] / 1000 for k, v in result.branch_stats.items()},
                    [c["item_id"] for c in result.candidates])

        for jd in jd_ids[:3]:
            retrieval(pool, jd)
            retrieval(db_connection, jd)
        retrieved = {"song song": [], "tuần tự": []}
        for jd in jd_ids:
            retrieved["song song"].append(retrieval(pool, jd))
            retrieved["tuần tự"].append(retrieval(db_connection, jd))
        print(f"Retrieval p95 parallel {p95([r[0] for r in retrieved['song song']]):.3f}s", flush=True)

        # Use full synthetic-dataset records for realistic CV facts, inside the
        # loaded 300k token store. Their token matrices came from real bge-m3.
        pools = [randomizer.sample(cvs, 200) for _ in jd_ids]
        runs = {}
        for device in ("cpu", "cuda") if torch.cuda.is_available() else ("cpu",):
            rerank_jd_to_cvs(db_connection, settings, snapshot, jd_ids[0], cv_ids=pools[0], N=30, persist=False,
                             reference_month="2026-12", bertscore_device=device)
            runs[device] = []
            for jd, cv_ids in zip(jd_ids, pools):
                result = rerank_jd_to_cvs(db_connection, settings, snapshot, jd, cv_ids=cv_ids, N=30, persist=False,
                                          reference_month="2026-12", bertscore_device=device)
                if result.degraded or len(result.results) != 200:
                    raise ValueError(f"Incomplete {device} rerank for {jd}: {result.degraded}")
                runs[device].append(result.timings)
            print(f"Rerank p95 {device} {p95([r['total'] for r in runs[device]]):.3f}s", flush=True)
        updates = m11_update(db_connection, pool, settings, snapshot, jd_ids[0])

    out = Path(args.out)
    raw = out.with_name(f"{out.stem}.samples.json")
    raw.parent.mkdir(parents=True, exist_ok=True)
    raw.write_text(json.dumps({"jds": jd_ids, "retrieval": retrieved, "rerank": runs, "updates": updates,
                               "tokens": storage}, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# M11 · Độ trễ và dung lượng kho 300.000 CV", "",
        f"Đo {len(jd_ids)} JD test khoá, seed 42, K = 200, một truy vấn tại một thời điểm. "
        f"PyTorch {torch.get_num_threads()} luồng, OMP_NUM_THREADS={os.getenv('OMP_NUM_THREADS', 'mặc định')}. "
        f"GPU {torch.cuda.get_device_name() if torch.cuda.is_available() else 'không khả dụng'}.",
        f"Config hash `{settings.config_hash()}`. Số liệu thô trong `{raw.name}`.", "",
        "Kho benchmark riêng sao theo phân bố Role, Skill và từ khoá của 1.200 CV gốc. "
        "Các vector tài liệu sao có nhiễu Gaussian theo seed và vẫn dùng HNSW m=16, ef_construction=200. "
        "Token tổng hợp là ma trận fp16 ngẫu nhiên chuẩn L2, nén zstd, lấy số span và số token theo mẫu gốc. "
        "Rerank dùng 200 CV gốc mỗi JD với dữ kiện có cấu trúc và token bge-m3 đã lưu.", "",
        "## Retrieval", "",
        "| Chế độ | Tổng p95 (ms) | Role p95 (n) | Skill p95 (n) | Semantic p95 (n) |",
        "|---|---:|---:|---:|---:|",
    ]
    for mode, samples in retrieved.items():
        columns = []
        for branch in ("role", "skill", "sem"):
            values = [times[branch] for _, times, _ in samples if times[branch] is not None]
            columns.append(f"{1000 * p95(values):.1f} ({len(values)})" if values else "— (0)")
        lines.append(f"| {mode} | {1000 * p95([row[0] for row in samples]):.1f} | " + " | ".join(columns) + " |")
    same = sum(a[2] == b[2] for a, b in zip(*retrieved.values()))
    lines.extend(["", f"Thứ tự Top 200 trùng giữa hai chế độ cho {same}/{len(jd_ids)} JD. "
                  "Bỏ lượt nhánh không có tín hiệu khỏi p95 nhánh. "
                  "Song song dùng ba kết nối chung snapshot qua pool. API hiện gọi retrieval với một kết nối.", "",
                  "## Rerank", "",
                  "| Thiết bị | Đọc token | BERTScore + title_match | Trạng thái + feature | Model + hiệu chỉnh + cổng | Tổng |",
                  "|---|---:|---:|---:|---:|---:|"])
    for device, samples in runs.items():
        series = [[r[k] for r in samples] for k in ("token_read", "bertscore", "model", "total")]
        series.insert(2, [r["statuses"] + r["features"] for r in samples])
        lines.append(f"| {device} | " + " | ".join(f"{p95(values):.3f} s" for values in series) + " |")
    nbytes = storage["bytes"]
    durability = " Bảng token benchmark dùng UNLOGGED để nạp dữ liệu tổng hợp." if storage["persistence"] == "u" else ""
    lines.extend(["", "Các mốc p95 tính độc lập sau warmup. Bản đo CUDA bật nhân ma trận trách nhiệm trên GPU "
                  "qua tham số nội bộ của runner. title_match và phần còn lại của pipeline chạy CPU. "
                  "API hiện chạy BERTScore trên CPU. Cả hai phép đo bỏ ghi kết quả match.", "",
                  "## Dung lượng", "",
                  f"`cv_span_tokens` chiếm **{nbytes / 10**9:.2f} GB** ({nbytes / count / 10**6:.3f} MB/CV), "
                  f"{storage['blocks']:,} hàng ở {storage['cvs']:,} CV có span. Dung lượng gồm heap, TOAST và index "
                  "đo bằng `pg_total_relation_size`." + durability, "",
                  "## Cập nhật CV", "",
                  f"{len(updates)} lần ghi phiên bản mới cho một CV demo, kể cả commit và chỉ mục, "
                  f"p95 **{1000 * p95([u['seconds'] for u in updates]):.1f} ms**, "
                  f"lớn nhất **{1000 * max(u['seconds'] for u in updates):.1f} ms**. "
                  f"Kết nối khác thấy đúng phiên bản mới ngay ở truy vấn kế tiếp {sum(u['visible'] for u in updates)}"
                  f"/{len(updates)} lần. Vector tài liệu và ma trận token được chuẩn bị trước mỗi phép đo, "
                  "truy vấn kiểm tra phạm vi gồm CV phiên bản cũ và mới.", ""])
    out.write_text("\n".join(lines), encoding="utf-8")
    print(args.out)
    return 0


def p95(values):
    import numpy as np

    return float(np.quantile(values, .95))


@contextmanager
def benchmark_pool(url):
    """Reuse three open connections for one benchmark request at a time."""
    from cvmatch.shared.database import connect

    class Pool:
        max_size = 3

        @contextmanager
        def connection(self):
            db_connection = available.pop()
            try:
                yield db_connection
            finally:
                available.append(db_connection)

    with ExitStack() as stack:
        available = [stack.enter_context(connect(url)) for _ in range(Pool.max_size)]
        yield Pool()


def m11_update(db_connection, pool, settings, snapshot, jd_id):
    from uuid import uuid4

    import numpy as np

    from cvmatch.shared.ai_models.encoder_interface import TokenEmb
    from cvmatch.shared.bertscore.stored_tokens import pack_tokens
    from cvmatch.demo.generate import make_cv
    from cvmatch.stage1_prepare_documents.cv.step09_embed import span_texts
    from cvmatch.stage1_prepare_documents.cv.cv_pipeline import build_cv_record
    from cvmatch.stage1_prepare_documents.cv.cv_record import CvContext, SpanTokens
    from cvmatch.stage1_prepare_documents.cv.step10_save import write_cv
    from cvmatch.stage3_score_and_rank.rank_candidates import token_version_for
    from cvmatch.stage2_find_candidates.find_candidates import retrieve_jd_to_cvs

    context = CvContext.create(settings, snapshot, hmac_key=uuid4().hex, ingest_ym="2026-12")
    raw, _ = make_cv(0, random.Random(42), role="java", level_idx=3)
    raw["email"] = f"m11-{uuid4().hex}@example.com"
    rng = np.random.default_rng(42)
    key = settings.models.embed.key
    candidate_ids = []
    updates = []
    try:
        for version in range(1, 12):
            record = build_cv_record({**raw, "summary": f"Kinh nghiệm phát triển phiên bản {version}."}, context)
            record.version = version
            record.unknown_skills = []
            record.vectors = {"embed_model": key, "doc_dense": rng.normal(size=1024).astype(np.float16)}
            record.token_model_rev = token_version_for(settings, key)
            record.span_tokens = []
            for span_id, text in span_texts(record, settings):
                words = text.split()
                matrix = rng.normal(size=(len(words), 1024)).astype(np.float32)
                matrix /= np.linalg.norm(matrix, axis=1, keepdims=True)
                size, tokens, blob = pack_tokens(TokenEmb(words, [(0, 0)] * len(words), matrix))
                record.span_tokens.append(SpanTokens(span_key=span_id, part=0, n_tokens=size, tokens_json=tokens,
                                                    emb=blob))
            candidate_ids.append(record.cv_id)
            start = time.perf_counter()
            write_cv(db_connection, record)
            duration = time.perf_counter() - start
            if version > 1:
                result = retrieve_jd_to_cvs(pool, settings, snapshot, jd_id, K=2, include_cv_ids=candidate_ids[-2:],
                                            persist=False)
                updates.append({"seconds": duration, "visible": result.n_pool == 1
                                and [c["item_id"] for c in result.candidates] == [record.cv_id]})
    finally:
        with db_connection.transaction():
            db_connection.execute("DELETE FROM cv WHERE cv_id=ANY(%s::uuid[])", (candidate_ids,))
            db_connection.execute("DELETE FROM ingest_log WHERE entity='cv' AND entity_id=ANY(%s)", (candidate_ids,))
    return updates
