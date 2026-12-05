"""Tests for core/cases.py: finding one client's intake records safely."""
import unittest

import pandas as pd

from core.anonymise import make_cfn
from core.cases import case_table, find_cases, to_cfn
from core.reports import load_intake_config

KEY = "k"


def record(org, register, date, forms="Physical;Sexual"):
    return {"org": org, "cfn": make_cfn(org, register, KEY), "intake_date": date,
            "violence_type": forms, "age_band": "25-34"}


class TestFindCases(unittest.TestCase):
    records = pd.DataFrame([
        record("Org A", "2026-0142", "2026-03-01"),
        record("Org A", "2026-0142", "2026-10-05", forms="Emotional / psychological"),
        record("Org A", "2026-0999", "2026-04-01"),
        record("Org B", "2026-0142", "2026-05-01"),  # same register number, other org
    ])

    def test_register_number_finds_every_intake_of_that_client_oldest_first(self):
        found = find_cases(self.records, "Org A", "2026-0142", KEY)
        self.assertEqual(found["intake_date"].tolist(), ["2026-03-01", "2026-10-05"])

    def test_spaces_and_letter_case_are_ignored_like_on_intake(self):
        self.assertEqual(len(find_cases(self.records, "Org A", "  2026-0142 ", KEY)), 2)

    def test_cfn_can_be_typed_in_any_case(self):
        cfn = make_cfn("Org A", "2026-0142", KEY)
        self.assertEqual(len(find_cases(self.records, "Org A", cfn.lower(), KEY)), 2)

    def test_other_organisations_cases_are_never_found(self):
        org_b_cfn = make_cfn("Org B", "2026-0142", KEY)
        self.assertTrue(find_cases(self.records, "Org A", org_b_cfn, KEY).empty)
        self.assertEqual(find_cases(self.records, "Org B", "2026-0142", KEY)["org"].tolist(),
                         ["Org B"])

    def test_exact_match_only(self):
        for partial in ["2026", "0142", "CFN-", ""]:
            with self.subTest(partial):
                self.assertTrue(find_cases(self.records, "Org A", partial, KEY).empty)

    def test_empty_box_gives_no_cfn(self):
        self.assertIsNone(to_cfn("   ", "Org A", KEY))


class TestCaseTable(unittest.TestCase):
    def test_one_column_per_intake_one_row_per_question(self):
        cfg = load_intake_config()
        found = find_cases(TestFindCases.records, "Org A", "2026-0142", KEY)
        table = case_table(found, cfg)
        self.assertEqual(list(table.columns), ["Intake 1: 2026-03-01", "Intake 2: 2026-10-05"])
        self.assertEqual(list(table.index), [f["label"] for f in cfg["fields"]])
        self.assertEqual(table.loc["Forms of abuse (tick all that apply)"].tolist(),
                         ["Physical, Sexual", "Emotional / psychological"])
        self.assertNotIn("2026-0142", table.to_string())  # register number never shown


if __name__ == "__main__":
    unittest.main()
