"""Hop nhat ba nhanh bang RRF va mo rong Semantic khi thieu ung vien. CV dong diem trong mot nhanh nhan hang
trung binh cua khoi (retrieve-2.1); `rank_<nhanh>` luu hang thi dau (so nguyen)."""

from fractions import Fraction

BRANCHES = ("role", "skill", "sem")


def tie_ranks(rows):
    """M12 D-2 buoc 4: (hang thi dau, hang trung binh cua khoi dong diem) cho tung dong theo thu tu nhanh tra ve.

    Dong diem = cung `score` va cung khoa pha hoa co nghia `tie` (neu nhanh co); thu tu ID trong khoi khong lot vao RRF.
    """
    out, start = [], 0
    rows = list(rows)
    while start < len(rows):
        key = (rows[start]["score"], rows[start].get("tie"))
        end = start
        while end + 1 < len(rows) and (rows[end + 1]["score"], rows[end + 1].get("tie")) == key:
            end += 1
        out.extend([(start + 1, Fraction(start + end + 2, 2))] * (end - start + 1))
        start = end + 1
    return out


def fuse(branches, limit, *, k=60, weights=(1, 1, 1)):
    entries = {}
    for branch in BRANCHES:
        rows = branches.get(branch, ())
        for row, (rank, mean_rank) in zip(rows, tie_ranks(rows)):
            item_id = str(row["item_id"])
            entries.setdefault(item_id, {})[branch] = (rank, float(row["score"]), mean_rank)

    ranked = []
    exact_weights = [Fraction(str(weight)) for weight in weights]
    for item_id, matches in entries.items():
        rrf = sum(weight / (k + matches[b][2])
                  for b, weight in zip(BRANCHES, exact_weights) if b in matches)
        best_rank = min(rank for rank, _, _ in matches.values())
        ranked.append((-rrf, best_rank, item_id))

    return [
        {"item_id": item_id, "final_rank": rank, "rrf": float(-negative_rrf),
         **{f"rank_{b}": entries[item_id].get(b, (None, None, None))[0] for b in BRANCHES},
         **{f"score_{b}": entries[item_id].get(b, (None, None, None))[1] for b in BRANCHES}}
        for rank, (negative_rrf, _, item_id) in enumerate(sorted(ranked)[:limit], 1)
    ]


def fuse_with_backfill(branches, limit, n_pool, fill_semantic, *, k=60, weights=(1, 1, 1)):
    candidates = fuse(branches, limit, k=k, weights=weights)
    if len(candidates) < min(limit, n_pool):
        candidates = fuse({**branches, "sem": fill_semantic()}, limit, k=k, weights=weights)
    return candidates


def append_unscored(candidates, eligible_ids):
    scored = {row["item_id"] for row in candidates}
    for item_id in sorted(set(map(str, eligible_ids)) - scored):
        candidates.append({
            "item_id": item_id, "final_rank": len(candidates) + 1, "rrf": None,
            **{f"rank_{b}": None for b in BRANCHES},
            **{f"score_{b}": None for b in BRANCHES},
        })
    return candidates
