"""Bước 2.3: gộp 3 danh sách của 3 nhánh bằng RRF (Reciprocal Rank Fusion).

    điểm RRF của một CV = tổng qua các nhánh có CV đó của: trọng số / (k + thứ hạng trong nhánh)      (k = 60)

Ví dụ: CV đứng hạng 1 nhánh Role, hạng 3 nhánh Skill, không có trong nhánh Semantic:
    1/(60+1) + 1/(60+3) = 0,0164 + 0,0159 = 0,0323
RRF chỉ dùng THỨ HẠNG, không dùng điểm, nên không cần quy đổi điểm của 3 nhánh về cùng thang. CV xuất hiện ở nhiều
nhánh được cộng dồn nên lên trên.

Nhiều CV bằng điểm trong một nhánh: cả khối nhận thứ hạng trung bình (vd 3 CV đồng hạng 2, 3, 4 -> mỗi CV hạng 3),
để thứ tự mã CV trong khối không ảnh hưởng tới RRF. Cột `rank_<nhánh>` vẫn lưu hạng kiểu thi đấu (số nguyên).
"""

from fractions import Fraction

BRANCHES = ("role", "skill", "sem")


def tie_ranks(rows):
    """(hạng kiểu thi đấu, hạng trung bình của khối bằng điểm) cho từng dòng, theo thứ tự nhánh trả về.

    Bằng điểm = cùng `score` và cùng khoá phá hoà `tie` (nếu nhánh có). Dùng Fraction (phân số chính xác) để
    hạng trung bình như 2,5 không bị sai số.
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
    """Gộp các nhánh -> `limit` ứng viên đầu, xếp theo RRF giảm dần, bằng nhau thì theo hạng tốt nhất rồi theo mã."""
    entries = {}            # mã CV -> {nhánh: (hạng, điểm, hạng trung bình)}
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
    """Gộp; nếu còn thiếu ứng viên so với `limit` thì lấy thêm từ nhánh Semantic rồi gộp lại."""
    candidates = fuse(branches, limit, k=k, weights=weights)
    if len(candidates) < min(limit, n_pool):
        candidates = fuse({**branches, "sem": fill_semantic()}, limit, k=k, weights=weights)
    return candidates


def append_unscored(candidates, eligible_ids):
    """Thêm vào cuối các CV qua điều kiện loại cứng nhưng không nhánh nào tìm thấy (không có điểm RRF)."""
    scored = {row["item_id"] for row in candidates}
    for item_id in sorted(set(map(str, eligible_ids)) - scored):
        candidates.append({
            "item_id": item_id, "final_rank": len(candidates) + 1, "rrf": None,
            **{f"rank_{b}": None for b in BRANCHES},
            **{f"score_{b}": None for b in BRANCHES},
        })
    return candidates
