"""Thu tu cot va chieu don dieu cua hai model rerank v2 (rr-4.0, plan F).

Model F (rerank-12): so chu-chu bang BERTScore (D1, B1, B_role, B_all, C2a/C4 qua rel(job)) + cosine tai lieu E1
+ su kien co cau truc (D3, A0, A1, C3a, A2). Model L (rerank-L8, du phong khi BERTScore loi): su kien + C2d/C4d
(rel theo nhom nghe KB) + E1. `extract` con tinh DM (mien nghiep vu, chi de giai thich).
"""

from typing import Literal

Model = Literal["F", "L"]

FEATURES_F = ("D1", "B1", "B_role", "B_all", "E1", "C2a", "C4", "D3", "A0", "A1", "C3a", "A2")
FEATURES_L = ("D3", "A0", "A1", "C3a", "A2", "C2d", "C4d", "E1")
EXTRA = ("DM",)
ALL_FEATURES = tuple(dict.fromkeys((*FEATURES_F, *FEATURES_L, *EXTRA)))
BERT_FEATURES = frozenset(("D1", "B1", "B_role", "B_all", "C2a", "C4", "DM"))
FEATURES = {"F": FEATURES_F, "L": FEATURES_L}
FEATURE_SCHEMA = {"F": "rerank-12", "L": "rerank-L8"}

_DIRECTIONS = {"C4": -1, "C4d": -1}


def monotone(features) -> tuple[int, ...]:
    return tuple(_DIRECTIONS.get(f, 1) for f in features)


MONOTONE_F = monotone(FEATURES_F)
MONOTONE_L = monotone(FEATURES_L)
MONOTONE = {"F": MONOTONE_F, "L": MONOTONE_L}
