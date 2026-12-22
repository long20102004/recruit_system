"""Loi BERTScore cua rerank v2 (thiet ke rerank muc 6, 15.2-15.4; plan M05).

Doc ma tran token DA LUU (`jd_criterion_tokens`, `cv_span_tokens`) -> moi CV mot phep nhan ma tran:

    S = X . Y^T     X: token moi tieu chi trach nhiem (ghep), Y: token moi span cua CV do (ghep)
    R[i, j] = mean_{a in i} max_{b in j} S[a, b]      (Recall, tieu chi JD la tham chieu)
    P[i, j] = mean_{b in j} max_{a in i} S[a, b]      (Precision, dung cho phan tich bullet lac de)

Span chia nhieu `part` (> 512 token) duoc ghep lai thanh mot span (cung span_id). Tieu chi cung vay.
title_match = max F1 giua token chuc danh JD ('T') va chuc danh 3 kinh nghiem gan nhat (`title:E0..E2`).
CV thieu ma tran token (loi luc nap) -> `ensure_cv_tokens` ma hoa ngay va ghi lai (muc 15.4).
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

TITLE = "T"
# Loai tieu chi JD duoc cham BERTScore voi span CV (rr-4.0): trach nhiem (responsibility_coverage,
# responsibility_in_role, trang thai), cau ky nang va mien nghiep vu (criteria_coverage, domain_match). Chuc danh cham
# rieng voi chuc danh tung cong viec (title_match, rel(job)).
SCORED_TYPES = ("responsibility", "skill_group", "domain")


def scored_ids(criteria) -> list[str]:
    return [c.criterion_id for c in criteria if c.type in SCORED_TYPES]


@dataclass
class TokenBlock:
    key: str
    emb: np.ndarray                     # (n, dim) float32, chuan L2
    tokens: list[str]
    offsets: list[tuple[int, int]]


@dataclass
class CvScores:
    """Ket qua cho mot CV. Hang = tieu chi (thu tu `crit_ids`), cot = span (thu tu `span_ids`)."""

    span_ids: list[str]
    R: np.ndarray
    P: np.ndarray
    title_f1: float | None = None                          # title_match: max tren `title_last_n` cong viec gan nhat
    best: dict[str, dict] = field(default_factory=dict)   # criterion_id -> {span_id, R, P, F1, align}
    job_title_f1: dict[int, float] = field(default_factory=dict)   # idx cong viec -> F1 chuc danh (rel(job))


def _merge(parts: list[tuple[int, TokenEmb]], key: str) -> TokenBlock:
    parts = sorted(parts, key=lambda x: x[0])
    embs = [p.emb for _, p in parts if len(p.tokens)]
    emb = np.concatenate(embs).astype(np.float32) if embs else np.zeros((0, 1024), np.float32)
    # fp16 storage perturbs unit norms. Restore cosine geometry in scoring precision.
    norms = np.linalg.norm(emb, axis=1, keepdims=True)
    np.divide(emb, norms, out=emb, where=norms > 0)
    return TokenBlock(key, emb, [t for _, p in parts for t in p.tokens], [o for _, p in parts for o in p.offsets])


def _unpack_rows(rows) -> list[TokenEmb]:
    with ThreadPoolExecutor(max_workers=8) as ex:      # zstd nha GIL
        return list(ex.map(lambda r: unpack_tokens(r["n_tokens"], r["tokens_json"], r["emb"]), rows))


def _fetch(db_connection, sql: str, params) -> list:
    """Doc dang nhi phan: bytea khong bi ma hex (nhanh gap doi qua mang Docker Desktop, do o plan M05)."""
    with db_connection.cursor(binary=True) as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def load_jd_tokens(db_connection, jd_id: str, version: int, token_matrix_version: str) -> dict[str, TokenBlock]:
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
    """cv_id -> span_key -> khoi token (gom ca 'title:E{i}')."""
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


# --------------------------------------------------------------------------- phep tinh


def _matmul(X: np.ndarray, Y: np.ndarray, device: str | None) -> np.ndarray:
    # fp32 ca tren GPU (tat TF32): fp16 lech R toi ~4e-4 so voi CPU va doi cau bang chung.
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


# Hai span giong het nhau van cho R / P lech vai ulp tuy vi tri cot trong phep nhan; coi chenh <= TIE_TOL la hoa.
TIE_TOL = 1e-6


def pick_evidence(R_i: np.ndarray, P_i: np.ndarray, tol: float = TIE_TOL) -> int:
    """j*: R lon nhat; hoa (trong dung sai) -> P lon nhat; van hoa -> span dau theo thu tu span_id da sap xep."""
    cand = np.flatnonzero(R_i >= R_i.max() - tol)
    cand = cand[P_i[cand] >= P_i[cand].max() - tol]
    return int(cand[0])


def _stack(blocks: list[TokenBlock]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    lens = np.array([len(b.emb) for b in blocks], dtype=np.int64)
    mat = np.concatenate([b.emb for b in blocks]) if lens.sum() else np.zeros((0, 1024), np.float32)
    starts = np.concatenate([[0], np.cumsum(lens)[:-1]]).astype(np.int64)
    return mat.astype(np.float32), lens, starts


def _block_scores(S: np.ndarray, rl, rs, cl, cs) -> tuple[np.ndarray, np.ndarray]:
    """S (tong token hang x tong token cot) -> R, P theo khoi. Khoi rong -> 0."""
    R = np.zeros((len(rl), len(cl)), np.float32)
    P = np.zeros_like(R)
    rok, cok = np.flatnonzero(rl > 0), np.flatnonzero(cl > 0)
    if not len(rok) or not len(cok):
        return R, P
    rowmax = np.maximum.reduceat(S, cs[cok], axis=1)                    # (token hang, khoi cot)
    R[np.ix_(rok, cok)] = np.add.reduceat(rowmax, rs[rok], axis=0) / rl[rok, None]
    colmax = np.maximum.reduceat(S, rs[rok], axis=0)                    # (khoi hang, token cot)
    P[np.ix_(rok, cok)] = np.add.reduceat(colmax, cs[cok], axis=1) / cl[None, cok]
    return R, P


def f1(r: float, p: float) -> float:
    return 0.0 if r + p <= 0 else 2 * r * p / (r + p)


def _word_spans(tokens: list[str]) -> list[tuple[int, int, str]]:
    """Gom token sentencepiece ('▁' mo dau tu moi) thanh tu -> [(dau, cuoi, tu da chuan hoa)]."""
    out: list[tuple[int, int, str]] = []
    for i, tok in enumerate(tokens):
        if not out or tok.startswith("▁"):
            out.append((i, i + 1, tok.lstrip("▁")))
        else:
            a, _, w = out[-1]
            out[-1] = (a, i + 1, w + tok)
    return [(a, b, strip_diacritics(normalize(w))) for a, b, w in out if w.strip()]


def without_phrases(block: TokenBlock, phrases: frozenset[tuple[str, ...]]) -> TokenBlock:
    """Bo cac hang token thuoc mot cum tu trong `phrases` (moi cum la tuple tu da chuan hoa). Bo het -> giu nguyen."""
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
    """Tu / cum tu chi cap bac (KB level_map + prep.level_aliases + prep.entry_level_keywords), da chuan hoa."""
    raw: set[str] = set()
    if snapshot is not None:
        raw.update(snapshot.level_map)
    if prep is not None:
        raw.update(getattr(prep, "level_aliases", {}) or {})
        raw.update(getattr(prep, "entry_level_keywords", []) or [])
    return frozenset(tuple(strip_diacritics(normalize(x)).replace("-", " ").split()) for x in raw if x.strip())


def title_level_words(settings, snapshot=None) -> frozenset[tuple[str, ...]]:
    """Cum tu cap bac can bo khi so chuc danh, theo `rerank.relevance.title_drop_level`."""
    return level_phrases(snapshot, settings.prep) if settings.rerank.relevance.title_drop_level else frozenset()


def score_top_k(jd: dict[str, TokenBlock], crit_ids: list[str], cvs: dict[str, dict[str, TokenBlock]], *,
                title_last_n: int = 3, device: str | None = None, align: bool = True,
                level_words: frozenset[tuple[str, ...]] = frozenset()) -> dict[str, CvScores]:
    """BERTScore moi cap (tieu chi trach nhiem, span) cho moi CV trong Top K.

    Moi CV mot phep nhan ma tran rieng: ket qua cua mot cap khong phu thuoc cac CV khac trong pool (thiet ke rerank
    muc 1), va chieu JD -> CV trung chieu CV -> JD."""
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
        sc = CvScores(span_ids=keys, R=R, P=P)
        for i, cid in enumerate(crit_ids):
            if n == 0 or xl[i] == 0:
                continue
            j = pick_evidence(R[i], P[i])
            r, p = float(R[i, j]), float(P[i, j])
            # R2: Recall cua span nhi (M13 D-5: khoang cach j* voi span nhi la dau vao cua mo hinh trang thai)
            r2 = float(np.partition(R[i], n - 2)[n - 2]) if n > 1 else 0.0
            best = {"span_id": keys[j], "R": r, "P": p, "F1": f1(r, p), "R2": r2}
            if align and S is not None:      # moi token JD -> token CV tot nhat trong span j* (to sang, M09)
                blk = S[xs[i]:xs[i] + xl[i], ys[j]:ys[j] + yl[j]]
                if blk.size:
                    b = blk.argmax(axis=1)
                    best["align"] = [[int(x), round(float(blk[a, x]), 4)] for a, x in enumerate(b)]
            sc.best[cid] = best
        out[cv] = sc
    # Chuc danh JD voi chuc danh tung cong viec (rieng vi so khoi nho): title_match va rel(job). Bo token tu cap bac
    # ("Senior", "Fresher"...): cap bac do level_fit do rieng; de lai thi "Senior QA" khop "Senior Java" chi nho chu Senior.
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
    """BERTScore F1 giua hai tieu chi (gop trung, muc 2 vai tro 6)."""
    if not len(a.emb) or not len(b.emb):
        return 0.0
    S = a.emb @ b.emb.T
    return f1(float(S.max(axis=1).mean()), float(S.max(axis=0).mean()))


# --------------------------------------------------------------------------- du phong: CV thieu token


def ensure_cv_tokens(db_connection, cv_ids: list[str], token_matrix_version: str, encoder, settings, matcher) -> list[str]:
    """Ma hoa ngay span + chuc danh cua cac CV chua co token `model_rev` va ghi vao `cv_span_tokens`.
    Tra ve cv_id da bo sung."""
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
    """Bo boc golden test (plan M05 muc 7): cung giao dien `recall_matrix` voi `BertScorer` v1 nhung moi ma tran
    token di qua dinh dang luu (float16 + zstd, `core.tokens.pack/unpack`) va diem tinh bang `score_top_k`."""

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
        order = [int(k[1:]) for k in sc.span_ids]          # span_ids sap theo chuoi -> doi ve thu tu goc
        R = np.zeros((len(jd_texts), len(cv_texts)), np.float32)
        P = np.zeros_like(R)
        R[:, order], P[:, order] = sc.R, sc.P
        return (R, P) if precision else R
