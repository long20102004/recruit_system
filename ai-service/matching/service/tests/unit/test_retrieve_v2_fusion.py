"""Kiem tra RRF, thu tu hoa diem, bu thieu va coverage cua nhom AND/OR."""

import pytest

from cvmatch.stage2_find_candidates.step2_branch_skills import coverage
from cvmatch.stage2_find_candidates.step3_merge_branches import fuse, fuse_with_backfill


def _rows(*ids, score=None):
    """Diem giam dan (khong dong diem) tru khi truyen `score` chung."""
    return [{"item_id": item_id, "score": len(ids) - i if score is None else score} for i, item_id in enumerate(ids)]


def test_rrf_absent_branch_has_no_contribution():
    result = fuse({"role": _rows("a", "b"), "sem": _rows("b", score=0.0)}, 2)
    assert [row["item_id"] for row in result] == ["b", "a"]
    assert result[0]["rrf"] == pytest.approx(1 / 61 + 1 / 62)
    assert result[0]["rank_skill"] is None
    assert result[0]["score_sem"] == 0.0
    assert result[1]["score_sem"] is None


def test_rrf_ties_use_best_single_rank_then_id():
    def ranked_list(prefix):
        return _rows(*(f"{prefix}{i:02d}" for i in range(61)), "a")

    # 1 / (60 + 1) = 2 / (60 + 62). ID thu tu nguoc voi hang don.
    result = fuse({"role": _rows("z"), "skill": ranked_list("s"), "sem": ranked_list("v")}, 125)
    by_id = {row["item_id"]: row for row in result}
    assert by_id["a"]["rrf"] == by_id["z"]["rrf"]
    assert by_id["z"]["final_rank"] < by_id["a"]["final_rank"]
    same_rank = fuse({"role": _rows("z", "a"), "skill": _rows("a", "z")}, 2)
    assert [row["item_id"] for row in same_rank] == ["a", "z"]


def test_backfill_replaces_semantic_list_and_fuses_again():
    def expanded():
        return _rows("c", "a", "b")

    result = fuse_with_backfill({"role": _rows("a"), "sem": _rows("a")}, 3, 10, expanded)
    assert [(row["item_id"], row["rank_sem"]) for row in result] == [("a", 2), ("c", 1), ("b", 3)]

    def unexpected():
        pytest.fail("du ung vien, khong can bu thieu")

    assert len(fuse_with_backfill({"role": _rows("a")}, 3, 1, unexpected)) == 1


def test_coverage_takes_best_option_per_required_group():
    java, kotlin, kafka = 1.0, 0.6, 0.0
    assert coverage([(java, kotlin), (kafka,)]) == 0.5
    assert coverage([(kotlin,), ()]) == 0.3
    assert coverage([]) == 0.0


def test_tied_scores_share_mean_rank_in_rrf():
    # a, b, c dong diem va dong khoa pha hoa o Role -> cung hang trung binh 2; ID khong lot vao RRF.
    role = [{"item_id": x, "score": 0.5, "tie": (0.9, "2026-01")} for x in ("a", "b", "c")]
    result = fuse({"role": role}, 3)
    assert all(row["rrf"] == pytest.approx(1 / 62) for row in result)
    assert [row["rank_role"] for row in result] == [1, 1, 1]
    # Khoa pha hoa khac -> khong con dong hang.
    role[0]["tie"] = (1.0, "2026-01")
    by_id = {row["item_id"]: row for row in fuse({"role": role}, 3)}
    assert by_id["a"]["rrf"] == pytest.approx(1 / 61) and by_id["b"]["rrf"] == pytest.approx(1 / 62.5)
    assert by_id["c"]["rank_role"] == 2
