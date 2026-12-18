import unittest
from decimal import Decimal
from unittest.mock import patch

import numpy as np

from src.io_utils import load_questions
from src.localization import localize_question
from src.rubric import evaluate_rubric
from src.scoring import award_points, evaluate_question


class CriterionPointsTest(unittest.TestCase):
    def assert_breakdown(self, total, criteria):
        self.assertEqual(sum(Decimal(str(c["points"])) for c in criteria), Decimal(str(total)))
        self.assertEqual(sum(Decimal(str(c["max_points"])) for c in criteria), 10)
        for c in criteria:
            self.assertLessEqual(0, c["points"])
            self.assertLessEqual(c["points"], c["max_points"])
            if not c["credit"]:
                self.assertEqual(c["points"], 0)

    def test_fractional_weights_preserve_both_totals_to_the_cent(self):
        criteria = [{"weight": 1 / 3, "credit": 1} for _ in range(3)]
        for hundredths in range(1001):
            target = hundredths / 100
            self.assertEqual(award_points(target, criteria), target)
            self.assert_breakdown(target, criteria)
        self.assertEqual([c["max_points"] for c in criteria], [3.34, 3.33, 3.33])

    def test_only_supported_criteria_receive_points_up_to_their_maxima(self):
        criteria = [{"weight": .4, "credit": 1}, {"weight": .35, "credit": .5},
                    {"weight": .25, "credit": 0}]
        for expected in [0, 3.19, 5.75, 6.37, 7.50]:
            total = award_points(expected, criteria)
            self.assertEqual(total, expected)
            self.assert_breakdown(total, criteria)
        self.assertEqual(award_points(9, criteria), 7.5)
        self.assertEqual([c["points"] for c in criteria], [4, 3.5, 0])

    def test_no_phantom_points_for_misconceptions_or_bare_keywords(self):
        question = load_questions()["questions"][0]
        wrong = " ".join(c["misconceptions"][0] for c in question["criteria"])
        keywords = ", ".join(h for c in question["criteria"] for h in c["hints"])
        calib = {"feature_columns": [], "coefficients": {}, "intercept": 10}
        for answer in [wrong, keywords, "Tôi chưa biết."]:
            with self.subTest(answer=answer), patch("src.scoring.load_calibration", return_value=calib):
                result = evaluate_question(question=question, answer=answer, mode="fast", language="vi")
                self.assertEqual(result["predicted_score"], 0)
                self.assert_breakdown(0, result["criterion_results"])

    def test_reference_negations_are_valid_in_both_languages(self):
        for question in load_questions()["questions"]:
            for language in ("vi", "en"):
                with self.subTest(question=question["id"], language=language):
                    q = localize_question(question, language)
                    rubric = evaluate_rubric(q["reference_answer"], q["criteria"], "fast", None,
                                             language=language)
                    self.assertEqual(rubric["missing_labels"], [])

    def test_full_reference_with_abbreviated_custom_labels(self):
        question = {"reference_answer": "Các giao dịch nên khóa theo cùng thứ tự và thử lại có giới hạn.",
                    "criteria": [{"key": "a", "label": "Thứ tự khóa nhất quán", "weight": 65},
                                 {"key": "b", "label": "Retry", "weight": 35}]}
        calib = {"feature_columns": [], "coefficients": {}, "intercept": 8}
        with patch("src.scoring.load_calibration", return_value=calib):
            result = evaluate_question(question=question, answer=question["reference_answer"],
                                       language="vi", mode="fast")
        self.assertEqual(result["predicted_score"], 9)
        self.assertEqual([c["points"] for c in result["criterion_results"]], [5.85, 3.15])

    def test_shared_subject_alone_does_not_prove_a_contradiction(self):
        criterion = load_questions()["questions"][6]["criteria"][0]
        for answer, similarities, expected in [
            ("Còn INNER JOIN bỏ khách đó.", [.8001, .688, .857], "partial"),
            ("INNER JOIN luôn giữ dòng trái không có cặp.", [.8353, .707, .887], "contradicted"),
        ]:
            scores = np.array(similarities)
            with patch("src.rubric.bertscore_prf", return_value=(scores, scores, scores)):
                rubric = evaluate_rubric(answer, [criterion], "bertscore", "stub")
            self.assertEqual(rubric["criterion_results"][0]["status"], expected)

    def test_paraphrase_needs_a_specific_hint_and_similarity_in_the_same_clause(self):
        criterion = {"key": "c1", "weight": 1, "label": "Cấu hình tự động",
                     "hints": ["classpath", "điều kiện"], "reference_answers": ["Cấu hình theo classpath."]}
        answer = "Boot chọn cấu hình mặc định theo classpath. Thông tin khác."
        for similarities, expected in [([.78, .4], "partial"), ([.4, .78], "missing")]:
            scores = np.array(similarities)
            with patch("src.rubric.bertscore_prf", return_value=(scores, scores, scores)):
                rubric = evaluate_rubric(answer, [criterion], "bertscore", "stub")
            self.assertEqual(rubric["criterion_results"][0]["status"], expected)

    def test_aliases_require_the_right_subject_and_polarity(self):
        bank = load_questions()["questions"]
        for question, index, answer, status in [
            (0, 0, "== kiểm tra có chung instance", "covered"),
            (0, 0, "== không kiểm tra chung instance", "contradicted"),
            (1, 2, "Key đã put thì em giữ nguyên các thuộc tính định danh.", "covered"),
            (1, 2, "Em giữ nguyên giá trị của biến đếm.", "missing"),
        ]:
            criterion = bank[question]["criteria"][index]
            scores = np.array([.72, .73, .74])
            with self.subTest(answer=answer), patch("src.rubric.bertscore_prf", return_value=(scores,) * 3):
                rubric = evaluate_rubric(answer, [criterion], "bertscore", "stub")
                self.assertEqual(rubric["criterion_results"][0]["status"], status)
