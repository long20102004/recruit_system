"""Bước 3.2: tính BERTScore giữa từng tiêu chí JD và từng câu kinh nghiệm của CV, từ vector token ĐÃ LƯU sẵn.

Với mỗi CV chỉ cần MỘT phép nhân ma trận:

    S = X · Yᵀ      X: vector mọi token của mọi tiêu chí (xếp chồng), Y: vector mọi token của mọi câu CV (xếp chồng)
                    S[a, b] = cosine giữa token a (của JD) và token b (của CV), vì mọi vector có độ dài 1

    R[i, j] = trung bình theo token a của tiêu chí i, của: max theo token b của câu j, của S[a, b]
              (Recall: câu CV j "phủ" được bao nhiêu ý của tiêu chí i)
    P[i, j] = trung bình theo token b của câu j, của: max theo token a của tiêu chí i, của S[a, b]
              (Precision: câu CV j có bao nhiêu phần nói đúng về tiêu chí i)

Ví dụ nhỏ: tiêu chí "xây dựng API" có 2 token, câu CV có 3 token, S là ma trận 2 x 3:
    S = [[0,9  0,2  0,3],      max theo hàng = [0,9; 0,8]  -> R = (0,9 + 0,8) / 2 = 0,85
         [0,1  0,8  0,4]]      max theo cột  = [0,9; 0,8; 0,4] -> P = 0,70

Mỗi tiêu chí chọn câu CV có R cao nhất làm "câu bằng chứng" (`pick_evidence`).
Câu / tiêu chí dài bị chia nhiều phần khi lưu thì được ghép lại thành một khối.
title_match = F1 lớn nhất giữa chức danh JD (khoá 'T') và chức danh của 3 công việc gần nhất ('title:E0'..'title:E2').
CV thiếu vector token (lỗi lúc nạp) -> `ensure_cv_tokens` tính ngay và ghi lại.
"""

from __future__ import annotations

import os
from collections import OrderedDict, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from threading import Lock

import numpy as np

from cvmatch.shared.ai_models.encoder_interface import TokenEmb
from cvmatch.shared.text_tools.normalize import normalize, strip_diacritics
from cvmatch.shared.bertscore.stored_tokens import unpack_tokens

TITLE = "T"          # mã tiêu chí chức danh
# Loại tiêu chí JD được so bằng BERTScore với câu CV: trách nhiệm, câu kỹ năng, miền nghiệp vụ.
# Chức danh được so riêng với chức danh từng công việc (title_match, mức liên quan của công việc).
SCORED_TYPES = ("responsibility", "skill_group", "domain")


def scored_ids(criteria) -> list[str]:
    """Mã các tiêu chí được so bằng BERTScore."""
    return [c.criterion_id for c in criteria if c.type in SCORED_TYPES]


@dataclass
class TokenBlock:
    """Vector token của một câu / tiêu chí (đã ghép các phần)."""

    key: str
    emb: np.ndarray                     # (số token, số chiều) float32, mỗi hàng độ dài 1
    tokens: list[str]
    offsets: list[tuple[int, int]]


@dataclass
class CvScores:
    """Kết quả cho một CV. Ma trận R, P: hàng = tiêu chí (theo `crit_ids`), cột = câu CV (theo `span_ids`)."""

    span_ids: list[str]
    R: np.ndarray
    P: np.ndarray
    title_f1: float | None = None                          # title_match: max trên `title_last_n` công việc gần nhất
    best: dict[str, dict] = field(default_factory=dict)   # mã tiêu chí -> câu bằng chứng {span_id, R, P, F1, R2, align}
    job_title_f1: dict[int, float] = field(default_factory=dict)   # vị trí công việc -> F1 chức danh với JD
    crit_ids: list[str] = field(default_factory=list)      # mã tiêu chí theo thứ tự hàng của R, P


def _merge(parts: list[tuple[int, TokenEmb]], key: str) -> TokenBlock:
    """Ghép các phần (theo số thứ tự phần) thành một khối, chuẩn hoá lại độ dài từng vector."""
    parts = sorted(parts, key=lambda x: x[0])
    embs = [p.emb for _, p in parts if len(p.tokens)]
    emb = np.concatenate(embs).astype(np.float32) if embs else np.zeros((0, 1024), np.float32)
    # Lưu dạng float16 làm độ dài vector lệch khỏi 1 chút -> chia lại cho độ dài để tích vô hướng đúng là cosine
    norms = np.linalg.norm(emb, axis=1, keepdims=True)
    np.divide(emb, norms, out=emb, where=norms > 0)
    return TokenBlock(key, emb, [t for _, p in parts for t in p.tokens], [o for _, p in parts for o in p.offsets])


def _unpack_rows(rows) -> list[TokenEmb]:
    with ThreadPoolExecutor(max_workers=8) as ex:      # giải nén zstd chạy song song được (không bị khoá GIL)
        return list(ex.map(lambda r: unpack_tokens(r["n_tokens"], r["tokens_json"], r["emb"]), rows))


def _fetch(db_connection, sql: str, params) -> list:
    """Đọc dạng nhị phân: cột bytea không bị đổi sang chuỗi hex, nhanh gấp đôi qua mạng Docker Desktop (đã đo)."""
    with db_connection.cursor(binary=True) as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def load_jd_tokens(db_connection, jd_id: str, version: int, token_matrix_version: str) -> dict[str, TokenBlock]:
    """Mã tiêu chí -> khối token, cho một phiên bản JD."""
    rows = _fetch(db_connection, "SELECT criterion_id, part, n_tokens, tokens_json, emb FROM jd_criterion_tokens"
                  " WHERE jd_id = %s AND version = %s AND model_rev = %s", (jd_id, version, token_matrix_version))
    parts: dict[str, list] = defaultdict(list)
    for r, e in zip(rows, _unpack_rows(rows)):
        parts[r["criterion_id"]].append((r["part"], e))
    return {k: _merge(v, k) for k, v in parts.items()}


class TokenCache:
    """Giu khoi token da doc, khoa (id, phien ban, model_rev): noi dung khong doi nen khong bao gio cu.

    Chi can khi may AI o xa DB (GPU thue noi ve VPS: ~160 ms moi luot, ~0,1 MB/s moi ket noi, ca kho JD ~150 MB).
    `CVMATCH_TOKEN_CACHE` = so JD / CV toi da; mac dinh 0 = tat, doc DB moi lan nhu cu.
    """

    def __init__(self, size: int):
        self.size, self._data, self._lock = size, OrderedDict(), Lock()

    def get(self, key):
        with self._lock:
            if key in self._data:
                self._data.move_to_end(key)
            return self._data.get(key)

    def put(self, key, blocks: dict[str, TokenBlock]) -> None:
        if self.size <= 0 or not blocks:      # chua co token thi khong nho, de lan sau doc lai
            return
        for block in blocks.values():
            block.emb.flags.writeable = False
        with self._lock:
            self._data[key] = blocks
            self._data.move_to_end(key)
            while len(self._data) > self.size:
                self._data.popitem(last=False)

    def drop(self, item_id: str) -> None:
        with self._lock:
            for key in [k for k in self._data if k[0] == item_id]:
                del self._data[key]


TOKENS = TokenCache(int(os.environ.get("CVMATCH_TOKEN_CACHE", "0")))
_CHUNK = 4      # doc tung nhom nho de het gio giua chung van giu duoc phan da doc


def _cached(keys: dict[str, tuple], read, tick) -> dict[str, dict[str, TokenBlock]]:
    out = {i: blocks for i, key in keys.items() if (blocks := TOKENS.get(key)) is not None}
    missing = [i for i in keys if i not in out]
    step = _CHUNK if TOKENS.size > 0 else max(1, len(missing))
    for n in range(0, len(missing), step):
        if n and tick:
            tick()
        got = read(missing[n:n + step])
        for i, blocks in got.items():
            TOKENS.put(keys[i], blocks)
        out.update(got)
    return out


def load_jd_tokens_many(db_connection, versions: dict[str, int], token_matrix_version: str, tick=None) -> dict[str, dict[str, TokenBlock]]:
    """`load_jd_tokens` cho nhieu JD, gop truy van: jd_id -> criterion_id -> khoi token."""
    def read(ids):
        rows = _fetch(db_connection, "SELECT t.jd_id, t.criterion_id, t.part, t.n_tokens, t.tokens_json, t.emb"
                      " FROM jd_criterion_tokens t JOIN unnest(%s::text[], %s::int[]) AS q(jd_id, version)"
                      " ON t.jd_id = q.jd_id AND t.version = q.version WHERE t.model_rev = %s",
                      (ids, [versions[i] for i in ids], token_matrix_version))
        return _group(rows, "jd_id", "criterion_id")

    found = _cached({i: (i, v, token_matrix_version) for i, v in versions.items()}, read, tick)
    return {i: found.get(i, {}) for i in versions}


def load_cv_tokens(db_connection, cv_ids: list[str], token_matrix_version: str, tick=None) -> dict[str, dict[str, TokenBlock]]:
    """cv_id -> mã câu -> khối token (gồm cả chức danh 'title:E{i}')."""
    def read(ids):
        rows = _fetch(db_connection, "SELECT cv_id::text AS cv_id, span_key, part, n_tokens, tokens_json, emb"
                      " FROM cv_span_tokens WHERE cv_id = ANY(%s::uuid[]) AND model_rev = %s", (ids, token_matrix_version))
        return _group(rows, "cv_id", "span_key")

    return _cached({str(i): (str(i), None, token_matrix_version) for i in cv_ids}, read, tick)


def _group(rows, owner: str, name: str) -> dict[str, dict[str, TokenBlock]]:
    parts: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for r, e in zip(rows, _unpack_rows(rows)):
        parts[r[owner]][r[name]].append((r["part"], e))
    return {i: {k: _merge(v, k) for k, v in blocks.items()} for i, blocks in parts.items()}


# --------------------------------------------------------------------------- phép tính


def _matmul(X: np.ndarray, Y: np.ndarray, device: str | None) -> np.ndarray:
    """X · Yᵀ, trên GPU nếu có. Dùng float32 đầy đủ (tắt TF32) để GPU và CPU cho cùng kết quả: độ chính xác thấp hơn
    làm R lệch tới ~4e-4 và có thể đổi câu bằng chứng được chọn."""
    if device and device.startswith("cuda"):
        import torch

        if torch.cuda.is_available():
            allow = torch.backends.cuda.matmul.allow_tf32
            torch.backends.cuda.matmul.allow_tf32 = False
            try:
                with torch.inference_mode():
                    x = torch.from_numpy(X).to(device, torch.float32)
                    y = torch.from_numpy(Y).to(device, torch.float32)
                    return (x @ y.T).cpu().numpy()
            finally:
                torch.backends.cuda.matmul.allow_tf32 = allow
    return X @ Y.T


# Hai câu giống hệt nhau vẫn có thể cho R / P lệch nhau ở chữ số cuối tuỳ vị trí cột trong phép nhân;
# chênh lệch <= TIE_TOL coi là bằng nhau.
TIE_TOL = 1e-6


def pick_evidence(R_i: np.ndarray, P_i: np.ndarray, tol: float = TIE_TOL) -> int:
    """Chọn câu bằng chứng cho một tiêu chí: R lớn nhất; bằng nhau -> P lớn nhất; vẫn bằng -> câu đầu theo mã câu."""
    cand = np.flatnonzero(R_i >= R_i.max() - tol)
    cand = cand[P_i[cand] >= P_i[cand].max() - tol]
    return int(cand[0])


def _stack(blocks: list[TokenBlock]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Xếp chồng các khối thành một ma trận -> (ma trận, số token mỗi khối, vị trí bắt đầu mỗi khối)."""
    lens = np.array([len(b.emb) for b in blocks], dtype=np.int64)
    mat = np.concatenate([b.emb for b in blocks]) if lens.sum() else np.zeros((0, 1024), np.float32)
    starts = np.concatenate([[0], np.cumsum(lens)[:-1]]).astype(np.int64)
    return mat.astype(np.float32), lens, starts


def _block_scores(S: np.ndarray, rl, rs, cl, cs) -> tuple[np.ndarray, np.ndarray]:
    """Từ ma trận S (mọi token JD x mọi token CV) tính R, P cho từng cặp (tiêu chí, câu). Khối rỗng -> 0.

    `rl`, `rs`: số token và vị trí bắt đầu của từng tiêu chí (hàng); `cl`, `cs`: như vậy cho từng câu (cột).
    Mẹo tăng tốc: `np.maximum.reduceat(S, starts, axis=1)` lấy max trên từng đoạn cột [starts[k], starts[k+1]) trong
    một lệnh, tức là "max theo token b của câu j" cho mọi câu cùng lúc, không cần vòng lặp Python.
    """
    R = np.zeros((len(rl), len(cl)), np.float32)
    P = np.zeros_like(R)
    rok, cok = np.flatnonzero(rl > 0), np.flatnonzero(cl > 0)      # chỉ các khối có token
    if not len(rok) or not len(cok):
        return R, P
    rowmax = np.maximum.reduceat(S, cs[cok], axis=1)                    # (token JD, câu): max trong từng câu
    R[np.ix_(rok, cok)] = np.add.reduceat(rowmax, rs[rok], axis=0) / rl[rok, None]   # trung bình trong từng tiêu chí
    colmax = np.maximum.reduceat(S, rs[rok], axis=0)                    # (tiêu chí, token CV): max trong từng tiêu chí
    P[np.ix_(rok, cok)] = np.add.reduceat(colmax, cs[cok], axis=1) / cl[None, cok]   # trung bình trong từng câu
    return R, P


def f1(r: float, p: float) -> float:
    """Trung bình điều hoà của Recall và Precision."""
    return 0.0 if r + p <= 0 else 2 * r * p / (r + p)


def _word_spans(tokens: list[str]) -> list[tuple[int, int, str]]:
    """Gom token của bge-m3 thành từ (token bắt đầu bằng '▁' là đầu một từ mới) -> [(token đầu, token cuối, từ)]."""
    out: list[tuple[int, int, str]] = []
    for i, tok in enumerate(tokens):
        if not out or tok.startswith("▁"):
            out.append((i, i + 1, tok.lstrip("▁")))
        else:
            a, _, w = out[-1]
            out[-1] = (a, i + 1, w + tok)
    return [(a, b, strip_diacritics(normalize(w))) for a, b, w in out if w.strip()]


def without_phrases(block: TokenBlock, phrases: frozenset[tuple[str, ...]]) -> TokenBlock:
    """Bỏ các token thuộc một cụm từ trong `phrases` (mỗi cụm là tuple các từ đã chuẩn hoá). Bỏ hết thì giữ nguyên.

    Dùng để bỏ từ cấp bậc khỏi chức danh trước khi so: without_phrases("Senior Java Developer", {("senior",)})
    -> chỉ còn token của "Java Developer".
    """
    if not phrases or not len(block.emb):
        return block
    words = _word_spans(block.tokens)
    drop: set[int] = set()
    longest = max(len(p) for p in phrases)
    for i in range(len(words)):
        for n in range(min(longest, len(words) - i), 0, -1):
            if tuple(w for _, _, w in words[i:i + n]) in phrases:
                drop.update(range(words[i][0], words[i + n - 1][1]))
                break
    if not drop or len(drop) >= len(block.emb):
        return block
    keep = [k for k in range(len(block.emb)) if k not in drop]
    return TokenBlock(block.key, block.emb[keep], [block.tokens[k] for k in keep],
                      [block.offsets[k] for k in keep] if block.offsets else [])


def level_phrases(snapshot=None, prep=None) -> frozenset[tuple[str, ...]]:
    """Các từ / cụm từ chỉ cấp bậc ("senior", "fresher", "mới tốt nghiệp"...) từ KB và cấu hình, đã chuẩn hoá."""
    raw: set[str] = set()
    if snapshot is not None:
        raw.update(snapshot.level_map)
    if prep is not None:
        raw.update(getattr(prep, "level_aliases", {}) or {})
        raw.update(getattr(prep, "entry_level_keywords", []) or [])
    return frozenset(tuple(strip_diacritics(normalize(x)).replace("-", " ").split()) for x in raw if x.strip())


def title_level_words(settings, snapshot=None) -> frozenset[tuple[str, ...]]:
    """Cụm từ cấp bậc cần bỏ khi so chức danh (chỉ khi bật `rerank.relevance.title_drop_level`)."""
    return level_phrases(snapshot, settings.prep) if settings.rerank.relevance.title_drop_level else frozenset()


def score_top_k(jd: dict[str, TokenBlock], crit_ids: list[str], cvs: dict[str, dict[str, TokenBlock]], *,
                title_last_n: int = 3, device: str | None = None, align: bool = True,
                level_words: frozenset[tuple[str, ...]] = frozenset()) -> dict[str, CvScores]:
    """BERTScore mọi cặp (tiêu chí, câu CV) cho mọi CV trong danh sách.

    Mỗi CV một phép nhân ma trận riêng, nên điểm của một cặp KHÔNG phụ thuộc các CV khác trong danh sách, và chiều
    JD -> CV cho đúng cùng điểm với chiều CV -> JD.
    """
    crit = [jd[c] if c in jd else TokenBlock(c, np.zeros((0, 1024), np.float32), [], []) for c in crit_ids]
    X, xl, xs = _stack(crit)
    out: dict[str, CvScores] = {}
    for cv, spans in cvs.items():
        keys = sorted(k for k, block in spans.items() if len(block.emb) and not k.startswith("title:"))
        n = len(keys)
        S = None
        if n and len(X):
            Y, yl, ys = _stack([spans[k] for k in keys])
            S = _matmul(X, Y, device)
            R, P = _block_scores(S, xl, xs, yl, ys)
        else:
            R = P = np.zeros((len(crit), n), np.float32)
        sc = CvScores(span_ids=keys, R=R, P=P, crit_ids=list(crit_ids))
        for i, cid in enumerate(crit_ids):
            if n == 0 or xl[i] == 0:
                continue
            j = pick_evidence(R[i], P[i])
            r, p = float(R[i, j]), float(P[i, j])
            # R2: Recall của câu tốt thứ nhì (khoảng cách giữa câu tốt nhất và câu nhì cho biết bằng chứng có nổi bật không)
            r2 = float(np.partition(R[i], n - 2)[n - 2]) if n > 1 else 0.0
            best = {"span_id": keys[j], "R": r, "P": p, "F1": f1(r, p), "R2": r2}
            if align and S is not None:      # mỗi token JD -> token CV giống nhất trong câu bằng chứng (để tô màu)
                blk = S[xs[i]:xs[i] + xl[i], ys[j]:ys[j] + yl[j]]
                if blk.size:
                    b = blk.argmax(axis=1)
                    best["align"] = [[int(x), round(float(blk[a, x]), 4)] for a, x in enumerate(b)]
            sc.best[cid] = best
        out[cv] = sc
    # Chức danh JD với chức danh từng công việc (tính riêng vì khối nhỏ): cho title_match và mức liên quan của công việc.
    # Bỏ token từ cấp bậc ("Senior", "Fresher"...): cấp bậc do level_fit đo riêng; để lại thì "Senior QA" khớp
    # "Senior Java" chỉ nhờ chữ "Senior".
    t = jd.get(TITLE)
    t = without_phrases(t, level_words) if t is not None else None
    for cv, spans in cvs.items():
        if t is None or not len(t.emb):
            continue
        per_job = {}
        for key, tb in spans.items():
            if key.startswith("title:E") and len(tb.emb):
                tb = without_phrases(tb, level_words)
                Sm = t.emb @ tb.emb.T
                per_job[int(key[7:])] = f1(float(Sm.max(axis=1).mean()), float(Sm.max(axis=0).mean()))
        if not per_job:
            continue
        sc = out.setdefault(cv, CvScores([], np.zeros((len(crit_ids), 0)), np.zeros((len(crit_ids), 0))))
        sc.job_title_f1 = per_job
        recent = [v for k, v in per_job.items() if k < title_last_n]
        sc.title_f1 = max(recent) if recent else None
    return out


def criteria_f1(a: TokenBlock, b: TokenBlock) -> float:
    """BERTScore F1 giữa hai tiêu chí (dùng để gộp tiêu chí trùng)."""
    if not len(a.emb) or not len(b.emb):
        return 0.0
    S = a.emb @ b.emb.T
    return f1(float(S.max(axis=1).mean()), float(S.max(axis=0).mean()))


# --------------------------------------------------------------------------- dự phòng: CV thiếu vector token


def ensure_cv_tokens(db_connection, cv_ids: list[str], token_matrix_version: str, encoder, settings, matcher) -> list[str]:
    """Tính ngay vector token cho câu + chức danh của các CV chưa có (theo phiên bản `token_matrix_version`) và ghi
    vào `cv_span_tokens`. Trả về các cv_id đã bổ sung."""
    from cvmatch.shared.database import insert_rows
    from cvmatch.shared.bertscore.stored_tokens import encode_token_matrices, pack_tokens
    from cvmatch.shared.bertscore.prepare_text import prepare_for_bertscore

    have = {r["cv_id"] for r in db_connection.execute(
        "SELECT DISTINCT cv_id::text AS cv_id FROM cv_span_tokens WHERE cv_id = ANY(%s::uuid[]) AND model_rev = %s",
        (list(cv_ids), token_matrix_version))}
    missing = [c for c in cv_ids if c not in have]
    if not missing:
        return []
    scope = set(settings.rerank.bertscore.span_scope)
    items: list[tuple[str, str]] = []
    for r in db_connection.execute("SELECT cv_id::text AS cv_id, span_id, section, text_raw FROM cv_bullet"
                          " WHERE cv_id = ANY(%s::uuid[]) AND span_id IS NOT NULL", (missing,)):
        if r["section"] in scope:
            items.append((f"{r['cv_id']}\x1f{r['span_id']}", r["text_raw"]))
    for r in db_connection.execute("SELECT cv_id::text AS cv_id, idx, title_raw FROM cv_experience WHERE cv_id = ANY(%s::uuid[])"
                          " AND kind IN ('job', 'intern') AND title_raw IS NOT NULL", (missing,)):
        items.append((f"{r['cv_id']}\x1ftitle:E{r['idx']}", r["title_raw"]))
    bertscore_settings = settings.bertscore
    prepped = [(k, prepare_for_bertscore(t, matcher, canonicalize_aliases=bertscore_settings.canonicalize_aliases, mask_numbers=bertscore_settings.mask_numbers).text)
               for k, t in items]
    rows = []
    for st in encode_token_matrices(encoder, prepped, layer=bertscore_settings.layer, max_tokens=settings.rerank.bertscore.max_tokens):
        cv, key = st.key.split("\x1f", 1)
        n, toks, blob = pack_tokens(st.emb)
        rows.append((cv, key, st.part, token_matrix_version, n, toks, blob))
    with db_connection.transaction():
        with db_connection.cursor() as cur:
            insert_rows(cur, "cv_span_tokens", ("cv_id", "span_key", "part", "model_rev", "n_tokens", "tokens_json",
                                                "emb"), rows, chunk=100)
    return missing


class StoredTokenScorer:
    """Dùng cho bộ test chuẩn (golden test): cùng cách gọi `recall_matrix` với bản tính trực tiếp
    (`evaluation/golden/reference.py`), nhưng vector token đi qua đúng định dạng lưu (float16 + zstd) và điểm tính bằng
    `score_top_k`, để kiểm việc lưu / đọc không làm lệch điểm."""

    def __init__(self, scorer):
        self.v1 = scorer
        self.settings = scorer.settings

    def recall_matrix(self, jd_texts: list[str], cv_texts: list[str], *, precision: bool = False):
        from cvmatch.shared.bertscore.stored_tokens import pack_tokens

        def blocks(texts, prefix):
            embs = self.v1.embed(self.v1.prepare_all(texts))
            return {f"{prefix}{k}": _merge([(0, unpack_tokens(*pack_tokens(e)))], f"{prefix}{k}") for k, e in enumerate(embs)}

        jd = blocks(jd_texts, "R")
        cv = blocks(cv_texts, "S")
        sc = score_top_k(jd, list(jd), {"cv": cv}, align=False)["cv"]
        order = [int(k[1:]) for k in sc.span_ids]          # span_ids sắp theo chuỗi -> đổi về thứ tự gốc
        R = np.zeros((len(jd_texts), len(cv_texts)), np.float32)
        P = np.zeros_like(R)
        R[:, order], P[:, order] = sc.R, sc.P
        return (R, P) if precision else R
