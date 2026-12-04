"""Unit tests for the pure (no-GnuCOBOL, no-LLM) parts of core.engine.

Run with: python3 -m unittest discover tests -v
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.engine import diff_reports, paragraph_line_map

SAMPLE_COBOL = os.path.join(
    os.path.dirname(__file__), "..", "samples", "payroll.cob"
)


class TestParagraphLineMap(unittest.TestCase):
    def test_maps_every_paragraph_in_order(self):
        source = (
            "PROCEDURE DIVISION.\n"
            "MAIN-PARA.\n"
            "    DISPLAY \"HI\".\n"
            "PROCESS-EMPLOYEE.\n"
            "    ADD 1 TO X.\n"
            "    MOVE X TO Y.\n"
        )
        paras = paragraph_line_map(source)
        self.assertEqual(
            [(p["name"], p["start"], p["end"]) for p in paras],
            [("MAIN-PARA", 2, 3), ("PROCESS-EMPLOYEE", 4, 6)],
        )

    def test_ignores_text_before_procedure_division(self):
        source = (
            "IDENTIFICATION DIVISION.\n"
            "PROGRAM-ID. DEMO.\n"
            "PROCEDURE DIVISION.\n"
            "ONLY-PARA.\n"
            "    STOP RUN.\n"
        )
        paras = paragraph_line_map(source)
        self.assertEqual([p["name"] for p in paras], ["ONLY-PARA"])

    def test_sample_payroll_has_expected_paragraphs(self):
        with open(SAMPLE_COBOL) as f:
            paras = paragraph_line_map(f.read())
        names = [p["name"] for p in paras]
        self.assertIn("MAIN-PARA", names)
        self.assertIn("PROCESS-EMPLOYEE", names)
        for p in paras:
            self.assertGreaterEqual(p["end"], p["start"])


class TestDiffReports(unittest.TestCase):
    COBOL_SOURCE = (
        "PROCEDURE DIVISION.\n"
        "MAIN-PARA.\n"
        "    PERFORM PROCESS-EMPLOYEE.\n"
        "PROCESS-EMPLOYEE.\n"
        "    ADD 1 TO X.\n"
    )

    def test_identical_reports_give_full_parity(self):
        lines = ["E0001 ALICE 1000", "E0002 BOB   2000"]
        rep = diff_reports(lines, list(lines), self.COBOL_SOURCE)
        self.assertEqual(rep["records_total"], 2)
        self.assertEqual(rep["records_identical"], 2)
        self.assertEqual(rep["parity_pct"], 100.0)
        self.assertTrue(all(r["match"] for r in rep["records"]))
        self.assertFalse(any("suspect_lines" in r for r in rep["records"]))

    def test_mismatch_maps_to_process_employee_paragraph(self):
        cobol = ["E0003 CAROL 3333.33"]
        python = ["E0003 CAROL 3333.34"]
        rep = diff_reports(cobol, python, self.COBOL_SOURCE)
        self.assertEqual(rep["records_identical"], 0)
        rec = rep["records"][0]
        self.assertFalse(rec["match"])
        self.assertEqual(
            rec["suspect_lines"],
            [{"paragraph": "PROCESS-EMPLOYEE", "lines": "4-5"}],
        )

    def test_trailing_whitespace_still_matches(self):
        rep = diff_reports(["E0001 PAD  "], ["E0001 PAD"], self.COBOL_SOURCE)
        self.assertTrue(rep["records"][0]["match"])

    def test_missing_python_record_is_flagged(self):
        rep = diff_reports(
            ["E0001 A 1", "E0002 B 2"], ["E0001 A 1"], self.COBOL_SOURCE
        )
        self.assertEqual(rep["records_total"], 2)
        self.assertEqual(rep["records"][1]["python"], "<missing>")
        self.assertFalse(rep["records"][1]["match"])
        self.assertEqual(rep["parity_pct"], 50.0)

    def test_empty_reports_give_zero_parity_not_division_error(self):
        rep = diff_reports([], [], self.COBOL_SOURCE)
        self.assertEqual(rep["records_total"], 0)
        self.assertEqual(rep["parity_pct"], 0.0)


if __name__ == "__main__":
    unittest.main()
