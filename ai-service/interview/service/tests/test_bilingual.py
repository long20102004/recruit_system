import json
import unittest
from unittest.mock import patch

import pandas as pd

from src.bootstrap import prepare
from src.calibration import bundled_calibration_path
from src.io_utils import DATA, load_questions
from src.localization import answer_language, localize_question
from src.scoring import combine_model_and_rubric, load_calibration
from src.train_bilingual import FEATURE_COLUMNS, SUPPLEMENT, VERSION, file_hash


class BilingualScoringTest(unittest.TestCase):
    def setUp(self):
        self.question = load_questions()["questions"][0]

    def test_native_language_selection_and_edited_rubric(self):
        self.assertEqual(answer_language("I compare the contents of two strings."), "en")
        self.assertEqual(answer_language("Em so sánh nội dung của hai chuỗi."), "vi")
        translated = localize_question(self.question, "en")
        self.assertNotEqual(translated["reference_answer"], self.question["reference_answer"])
        self.assertEqual([c["key"] for c in translated["criteria"]], ["c1", "c2", "c3"])
        self.assertIs(localize_question(self.question, "vi"), self.question)
        database_criteria = [{**c, "key": f"c{index}"} for index, c in
                             enumerate(reversed(self.question["criteria"]), start=91)]
        database_question = {**self.question, "criteria": database_criteria}
        localized = localize_question(database_question, "en")
        self.assertEqual([c["key"] for c in localized["criteria"]], ["c91", "c92", "c93"])
        self.assertEqual([c["label"] for c in localized["criteria"]],
                         [c["label"] for c in reversed(translated["criteria"])])
        edited = {**self.question, "criteria": [
            {**self.question["criteria"][0], "misconceptions": ["A custom rule."]},
            *self.question["criteria"][1:]
        ]}
        self.assertIs(localize_question(edited, "en"), edited)

    def test_bundled_model_is_selected_and_does_not_train_on_start(self):
        with patch.dict("os.environ", {"HIRELENS_BILINGUAL_CALIBRATION": "v1"}, clear=True), patch("src.bootstrap.subprocess.run") as train:
            prepare()
            train.assert_not_called()
            load_calibration.cache_clear()
            model = load_calibration("bertscore")
            self.assertEqual(model["model_version"], VERSION)
            self.assertEqual(model["feature_columns"], FEATURE_COLUMNS)
            self.assertEqual(set(model["score_blend"]), {"vi", "en"})
            self.assertGreater(model["training"]["mohler"]["train"], 0)
            self.assertEqual(model["training"]["interview"]["assistant_authored"]["sha256"],
                             file_hash(SUPPLEMENT))
            load_calibration.cache_clear()
        with patch.dict("os.environ", {"HIRELENS_USE_BUNDLED_CALIBRATION": "false"}, clear=True):
            self.assertIsNone(bundled_calibration_path("bertscore"))
        with patch.dict("os.environ", {"HIRELENS_BERT_MODEL": "custom"}, clear=True):
            self.assertIsNone(bundled_calibration_path("bertscore"))

    def test_labeled_examples_cover_every_bank_question_in_both_languages(self):
        samples = pd.read_csv(SUPPLEMENT)
        self.assertEqual(len(samples), 180)
        self.assertTrue(samples["id"].is_unique)
        self.assertTrue(samples["target_score"].between(0, 10).all())
        self.assertEqual(set(samples["label_source"]), {"assistant_authored"})
        bank = json.loads((DATA / "interview_bank_en.json").read_text(encoding="utf-8"))
        self.assertEqual(set(samples["question_id"]), set(bank))
        self.assertTrue((samples.groupby(["question_id", "language"]).size() == 3).all())

    def test_blend_preserves_zero_coverage_and_stuffing_caps(self):
        self.assertEqual(combine_model_and_rubric(10, {"coverage_score": 0},
                                                model_weight=.75, coverage_margin=4), 2)
        self.assertEqual(combine_model_and_rubric(10, {"coverage_score": .8, "keyword_only": True},
                                                model_weight=.75, coverage_margin=4), 1)
        self.assertEqual(combine_model_and_rubric(4, {"coverage_score": 1}, reference_match=True), 10)
        self.assertLess(combine_model_and_rubric(4, {"coverage_score": .5}, reference_match=True), 10)
