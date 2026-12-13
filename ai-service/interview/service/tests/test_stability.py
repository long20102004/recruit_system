import json
import unittest
from unittest.mock import patch

import pandas as pd

from src.calibration import bundled_calibration_path
from src.scoring import score_with_calibration
from src.train_stability import COLUMNS, EXTRA, PAIR, VARIANTS, VERSION, file_hash, metrics


class ParaphraseStabilityTest(unittest.TestCase):
    def test_v2_bundle_loads_with_its_training_provenance(self):
        with patch.dict("os.environ", {"HIRELENS_BILINGUAL_CALIBRATION": "v2"}, clear=True):
            path = bundled_calibration_path("bertscore")
            model = json.loads(path.read_text(encoding="utf-8"))
        training = model["training"]
        self.assertEqual(model["model_version"], VERSION)
        self.assertEqual(model["feature_columns"], COLUMNS)
        self.assertEqual(training["interview_file_hashes"][EXTRA.name], file_hash(EXTRA))
        self.assertGreater(training["mohler"]["train"], 0)
        self.assertTrue(set(training["train_questions"]).isdisjoint(training["test_questions"]))

    def test_added_data_contains_same_target_paraphrases_per_language_and_question(self):
        frame = pd.read_csv(EXTRA)
        self.assertTrue(frame["id"].is_unique)
        self.assertTrue(frame["answer"].str.strip().ne("").all())
        self.assertEqual(frame["language"].value_counts().to_dict(), {"en": 120, "vi": 120})
        self.assertEqual(len(frame.groupby(["question_id", "language"])), 60)
        for _, group in frame.groupby(["question_id", "language"]):
            self.assertCountEqual(group["variant"], VARIANTS)
            self.assertEqual(group.loc[group["variant"].isin(PAIR), "target_score"].tolist(), [10.0, 10.0])

    def test_ordering_requires_both_paraphrases_to_outrank_partial_and_wrong(self):
        sample = pd.read_csv(EXTRA).iloc[:8].copy()
        sample["prediction"] = [9, 6, 4, 1, 9, 3, 4, 1]
        result = metrics(sample, "prediction")
        self.assertEqual(result["ordered_groups"], 1)
        self.assertEqual(result["groups"], 2)
        self.assertAlmostEqual(result["paraphrase_gap"], 4.5)

    def test_artifact_can_use_rubric_features_with_the_existing_scoring_guards(self):
        rubric = {"coverage_score": .5, "keyword_only": False,
                  "criterion_results": [
                      {"weight": .5, "semantic_f1": .9, "status": "covered"},
                      {"weight": .5, "semantic_f1": .6, "status": "contradicted"},
                  ]}
        artifact = {"feature_columns": ["rubric_coverage"],
                    "coefficients": {"rubric_coverage": 12}, "intercept": 0,
                    "score_blend": {"en": {"model_weight": 1}}}
        self.assertEqual(score_with_calibration({}, rubric, artifact, "en", reference_match=False), 6)
        self.assertEqual(score_with_calibration({}, {**rubric, "keyword_only": True}, artifact, "en",
                                                reference_match=False), 1)
