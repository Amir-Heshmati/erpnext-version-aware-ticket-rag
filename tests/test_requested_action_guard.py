"""Regression cases for explicit-action detection in the public demo."""

import json
from pathlib import Path
import unittest

from scripts import requested_action_guard as guard


class RequestedActionGuardTests(unittest.TestCase):
    def test_direct_grouping_requests_require_grouping_evidence(self):
        questions = (
            "I need it to group picks by aisle before printing.",
            "Can you group picks by aisle?",
            "Could you please group picks by aisle?",
            "Please group picks by aisle.",
            "Please group picks by aisle. The report already imports correctly.",
        )
        for question in questions:
            with self.subTest(question=question):
                self.assertEqual(guard.missing_operations(question, "Import standalone Pick Lists."), ["group"])
                self.assertEqual(guard.missing_operations(question, "Group picks by aisle."), [])

    def test_polite_diagnosis_is_not_an_operation_request(self):
        self.assertEqual(
            guard.requested_operations("Can you explain why the existing group is missing?"),
            set(),
        )
        self.assertEqual(
            guard.requested_operations("Please explain why the export is empty."),
            set(),
        )

    def test_existing_persian_export_check(self):
        self.assertEqual(guard.missing_operations("می‌خوام فایل اکسل بگیرم.", "Show the missing rate."), ["export"])
        self.assertEqual(guard.missing_operations("چطور به CSV ببرم؟", "Export to CSV."), [])

    def test_polite_requests_across_workflows(self):
        cases = (
            ("Please sort the payment rows by posting date.", "Refresh cleared payments.", "Sort payments by posting date.", "sort"),
            ("Could you copy the work order operations?", "Show operation status.", "Copy work order operations.", "copy"),
            ("Can you export the bank reconciliation?", "Show a missing exchange rate.", "Export bank reconciliation to CSV.", "export"),
            ("Would you remove the stale asset repair bundle?", "Price the bundle at completion.", "Remove the stale serial bundle.", "delete"),
        )
        for question, unrelated, supporting, operation in cases:
            with self.subTest(operation=operation):
                self.assertEqual(guard.missing_operations(question, unrelated), [operation])
                self.assertEqual(guard.missing_operations(question, supporting), [])

    def test_archived_answers_survive_extended_guard(self):
        root = Path(__file__).resolve().parents[1] / "eval"
        accepted_count = 0
        for suite in ("v3", "v4", "v5"):
            cases = [json.loads(line) for line in (root / f"test-{suite}.jsonl").read_text(
                encoding="utf-8").splitlines()]
            questions = {case["id"]: case["question"] for case in cases}
            predictions = root / "export-retest" / suite / "paired-predictions.jsonl"
            for line in predictions.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                if row["evidence_answer"]:
                    accepted_count += 1
                    with self.subTest(case=row["id"]):
                        self.assertEqual(guard.missing_operations(
                            questions[row["id"]], row["evidence_answer"]["evidence"]), [])
        self.assertEqual(accepted_count, 13)

    def test_public_notebook_uses_the_same_guard(self):
        path = Path(__file__).resolve().parents[1] / "erpnext_ticket_rag.ipynb"
        notebook = json.loads(path.read_text(encoding="utf-8"))
        cell = next(cell for cell in notebook["cells"]
                    if cell.get("metadata", {}).get("id") == "bilingual-evidence-policy")
        script = Path(guard.__file__).read_text(encoding="utf-8")
        self.assertTrue("".join(cell["source"]).startswith(script))


if __name__ == "__main__":
    unittest.main()
