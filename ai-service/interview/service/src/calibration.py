"""Resolve the packaged calibration or the locally trained artifact."""
from __future__ import annotations

import os
from pathlib import Path

from .io_utils import DATA, OUTPUT
from .semantic import DEFAULT_MODEL


BILINGUAL_CALIBRATIONS = {
    "v1": "calibration_bertscore_bilingual.json",
    "v2": "calibration_bertscore_stability.json",
}
DEFAULT_BILINGUAL_CALIBRATION = "v1"


def bundled_calibration_path(mode: str) -> Path | None:
    if (mode != "bertscore"
            or os.getenv("HIRELENS_USE_BUNDLED_CALIBRATION", "true").lower() != "true"
            or os.getenv("HIRELENS_BERT_MODEL", DEFAULT_MODEL) != DEFAULT_MODEL
            or os.getenv("HIRELENS_QUESTIONS")
            or os.getenv("HIRELENS_ANSWERS")):
        return None
    version = os.getenv("HIRELENS_BILINGUAL_CALIBRATION") or DEFAULT_BILINGUAL_CALIBRATION
    if version not in BILINGUAL_CALIBRATIONS:
        raise ValueError(f"Unknown bilingual calibration version: {version}")
    return DATA / BILINGUAL_CALIBRATIONS[version]


def calibration_path(mode: str) -> Path:
    return bundled_calibration_path(mode) or OUTPUT / f"calibration_{mode}.json"
