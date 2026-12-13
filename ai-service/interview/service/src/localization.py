"""Choose the matching answer reference for the shipped bilingual question bank."""
from __future__ import annotations

import json
from functools import lru_cache
from math import isclose
from pathlib import Path

from .io_utils import DATA, load_questions


@lru_cache(maxsize=1)
def _detector_factory():
    from langdetect.detector_factory import PROFILES_DIRECTORY, DetectorFactory

    factory = DetectorFactory()
    factory.load_json_profile([
        (Path(PROFILES_DIRECTORY) / language).read_text(encoding="utf-8")
        for language in ("vi", "en")
    ])
    factory.set_seed(0)
    return factory


def answer_language(answer: str) -> str:
    from langdetect.lang_detect_exception import LangDetectException

    try:
        detector = _detector_factory().create()
        detector.append(answer)
        if detector.detect() == "en":
            return "en"
    except LangDetectException:
        pass
    return "vi"


@lru_cache(maxsize=1)
def _localized_questions():
    english = json.loads((DATA / "interview_bank_en.json").read_text(encoding="utf-8"))
    vietnamese = load_questions(DATA / "interview_bank_v2.json")["questions"]
    return {q["question"]: (q, english[q["id"]]) for q in vietnamese}


def _translated_criteria(given: list[dict], canonical: list[dict], english: list[dict]) -> list[dict] | None:
    # Spring sends DB-generated criterion IDs. Verify the content and keep those IDs in the response.
    by_label = {criterion["label"]: criterion for criterion in canonical}
    english_by_key = {criterion["key"]: criterion for criterion in english}
    if len(given) != len(canonical) or {criterion["label"] for criterion in given} != set(by_label):
        return None
    localized = []
    for actual in given:
        expected = by_label[actual["label"]]
        if not isclose(actual["weight"], expected["weight"]):
            return None
        for field in ("hints", "reference_answers", "misconceptions"):
            if set(actual.get(field, [])) != set(expected[field]):
                return None
        localized.append({**english_by_key[expected["key"]], "key": actual["key"]})
    return localized


def localize_question(question: dict, language: str) -> dict:
    if language != "en":
        return question
    pair = _localized_questions().get(question.get("question", "").strip())
    if pair:
        original, translated = pair
        if question["reference_answer"].strip() == original["reference_answer"]:
            criteria = _translated_criteria(question["criteria"], original["criteria"],
                                            translated["criteria"])
            if criteria is not None:
                return {**question, "reference_answer": translated["reference_answer"],
                        "criteria": criteria}
    return question
