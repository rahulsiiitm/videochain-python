from __future__ import annotations

import unittest

from vidchain.evaluation import EvalCase, evaluate_predictions, score_case


class EvaluationTests(unittest.TestCase):
    def test_scores_timestamp_tolerance_and_terms(self):
        case = EvalCase(
            id="door",
            question="When did the person enter?",
            expected_timestamps=(10.0, 20.0),
            expected_terms=("person", "door"),
            tolerance_seconds=1.0,
        )
        prediction = {
            "answer": "A person entered through the door.",
            "grounded": True,
            "evidence": [{"timestamp": 10.5}, {"timestamp": 30.0}],
        }

        score = score_case(case, prediction)

        self.assertEqual(0.5, score["timestamp_recall"])
        self.assertEqual(0.5, score["evidence_precision"])
        self.assertEqual(1.0, score["term_recall"])

    def test_missing_prediction_is_counted_as_failure(self):
        report = evaluate_predictions(
            [EvalCase(id="missing", question="What happened?", expected_timestamps=(1.0,))],
            {},
        )

        self.assertEqual(1, report["summary"]["case_count"])
        self.assertEqual(0.0, report["summary"]["timestamp_recall"])
        self.assertEqual(0.0, report["summary"]["grounded_rate"])


if __name__ == "__main__":
    unittest.main()
