"""M12 D-2: khoang kinh nghiem muc tieu va fit cua nhanh Role (retrieve-2.1)."""

import pytest

from cvmatch.shared.settings import RoleTargetRange
from cvmatch.stage2_find_candidates.step2_branch_role import fit, target_range

CFG = RoleTargetRange()


def test_target_range_prefers_years_then_level_then_saturation():
    assert target_range(2, 4, 4, CFG) == (24, 48)          # nam cua JD thang cap bac
    assert target_range(2, None, None, CFG) == (24, 60)    # thieu max -> lo + 36
    assert target_range(None, 1, None, CFG) == (0, 12)
    assert target_range(None, None, 1, CFG) == (0, 12)     # fresher
    assert target_range(None, None, 4, CFG) == (48, None)  # senior, khong gioi han tren
    assert target_range(None, None, None, CFG) == (24, None)


def test_fit_inside_below_and_above_range():
    assert fit(10, 0, 12, CFG) == 1.0
    assert fit(3, 6, 36, CFG) == pytest.approx(0.5)
    assert fit(36 + 30, 6, 36, CFG) == pytest.approx(0.8)  # vuot 30 thang -> giam nua duong toi san 0,6
    assert fit(500, 6, 36, CFG) == 0.6
    assert fit(500, 48, None, CFG) == 1.0
    # Khong co nam / cap bac: bao hoa o 24 thang nhu xep giam dan cu nhung khong uu tien CV qua lau nam
    assert fit(12, 24, None, CFG) == pytest.approx(0.5) and fit(120, 24, None, CFG) == 1.0
