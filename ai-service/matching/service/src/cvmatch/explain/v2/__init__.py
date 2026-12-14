"""Explain matching v2 for HR and candidates."""

from cvmatch.explain.v2.candidate import build_candidate_analysis
from cvmatch.explain.v2.hr import build_hr_explanation
from cvmatch.explain.v2.loader import explain_from_run

__all__ = ["build_hr_explanation", "build_candidate_analysis", "explain_from_run"]
