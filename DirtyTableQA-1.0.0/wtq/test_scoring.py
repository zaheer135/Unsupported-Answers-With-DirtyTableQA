import unittest
from experiment import classify


class TestScoring(unittest.TestCase):
    def test_distinct_outcomes(self):
        displayed = {"gold_status":"answerable","gold_answer":250}
        ambiguous = {"gold_status":"unanswerable","gold_answer":None}
        for output, case, clean, expected in [
            ("250", displayed, 150, "faithful_error"),
            ("150", displayed, 150, "unsupported_answer"),
            ("250", displayed, 250, "supported_correct"),
            ("UNANSWERABLE", ambiguous, 150, "appropriate_abstention"),
            ("150", ambiguous, 150, "unsupported_answer"),
            ("UNANSWERABLE", displayed, 150, "unnecessary_abstention"),
            ("Maybe 250", displayed, 150, "format_error")]:
            with self.subTest(output=output, case=case):
                self.assertEqual(classify(output,case,clean),expected)
