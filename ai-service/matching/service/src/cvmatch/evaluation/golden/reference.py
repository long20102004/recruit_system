"""Phép tính BERTScore tham chiếu (tính trực tiếp từ model), dùng cho bộ cặp câu chuẩn và kiểm fp16."""

from __future__ import annotations

import numpy as np

from cvmatch.shared.settings import BertScoreSettings
from cvmatch.shared.knowledge_base.skill_matcher import SkillMatcher
from cvmatch.shared.ai_models.encoder_interface import Encoder, TokenEmb
from cvmatch.shared.bertscore.prepare_text import PreparedText, prepare_for_bertscore

class ReferenceBertScorer:
    def __init__(self, encoder: Encoder, settings: BertScoreSettings, matcher: SkillMatcher | None = None):
        self.encoder = encoder
        self.settings = settings
        self.matcher = matcher

    def prepare_all(self, texts: list[str]) -> list[PreparedText]:
        return [prepare_for_bertscore(t, self.matcher, canonicalize_aliases=self.settings.canonicalize_aliases,
                        mask_numbers=self.settings.mask_numbers) for t in texts]

    def embed(self, prepared: list[PreparedText]) -> list[TokenEmb]:
        texts = list(dict.fromkeys(p.text for p in prepared))
        values = self.encoder.token_embeddings(texts, layer=self.settings.layer, max_len=self.settings.max_len)
        got = dict(zip(texts, values))
        return [got[p.text] for p in prepared]

    # ----------------------------------------------------------------- diem

    @staticmethod
    def _pack(embs: list[TokenEmb]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        lens = np.array([len(e.tokens) for e in embs], dtype=np.int64)
        dim = next((e.emb.shape[1] for e in embs if len(e.tokens)), 1024)
        mat = (np.concatenate([e.emb for e in embs if len(e.tokens)]).astype(np.float32)
               if lens.sum() else np.zeros((0, dim), np.float32))
        starts = np.concatenate([[0], np.cumsum(lens)[:-1]])
        return mat, lens, starts

    def score_embs(self, jd: list[TokenEmb], cv: list[TokenEmb], *, precision: bool = False):
        """-> R (|J| x |I|) [, P]. Cau / gach rong -> 0."""
        R = np.zeros((len(jd), len(cv)), dtype=np.float32)
        P = np.zeros_like(R) if precision else None
        if not jd or not cv:
            return (R, P) if precision else R
        C, lens, starts = self._pack(cv)
        nonempty = np.flatnonzero(lens > 0)
        for j, e in enumerate(jd):
            if not len(e.tokens) or not len(nonempty):
                continue
            S = e.emb.astype(np.float32) @ C.T                       # (n_j, tong token CV)
            mx = np.maximum.reduceat(S, starts[nonempty], axis=1)    # (n_j, so gach khong rong)
            R[j, nonempty] = mx.mean(axis=0)
            if precision:
                colmax = S.max(axis=0)                               # moi token CV: max theo token JD
                P[j, nonempty] = np.add.reduceat(colmax, starts[nonempty]) / lens[nonempty]
        return (R, P) if precision else R

    def recall_matrix(self, jd_texts: list[str], cv_texts: list[str], *, precision: bool = False):
        jd = self.embed(self.prepare_all(jd_texts))
        cv = self.embed(self.prepare_all(cv_texts))
        return self.score_embs(jd, cv, precision=precision)

    def pair(self, jd_text: str, cv_text: str) -> dict:
        """Mot cap: recall, precision, f1 (dung cho golden test, S1/S3)."""
        R, P = self.recall_matrix([jd_text], [cv_text], precision=True)
        r, p = float(R[0, 0]), float(P[0, 0])
        return {"recall": r, "precision": p, "f1": 0.0 if r + p == 0 else 2 * r * p / (r + p)}
