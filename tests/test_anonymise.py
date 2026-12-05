"""Tests for core/anonymise.py: Client File Numbers and small-number suppression."""
import re
import unittest

import pandas as pd

from core.anonymise import make_cfn, suppress, suppression_mask

KEY = "test-key"


class TestClientFileNumber(unittest.TestCase):
    def test_format_is_cfn_dash_six_characters(self):
        self.assertRegex(make_cfn("Org A", "REG-1", KEY), r"^CFN-[A-Z2-7]{6}$")

    def test_same_input_gives_same_cfn(self):
        self.assertEqual(make_cfn("Org A", "REG-1", KEY), make_cfn("Org A", "REG-1", KEY))

    def test_spaces_and_letter_case_are_ignored(self):
        self.assertEqual(make_cfn("Org A", " reg-1 ", KEY), make_cfn("Org A", "REG-1", KEY))

    def test_same_register_number_at_two_orgs_gives_two_cfns(self):
        self.assertNotEqual(make_cfn("Org A", "REG-1", KEY), make_cfn("Org B", "REG-1", KEY))

    def test_different_key_gives_different_cfn(self):
        self.assertNotEqual(make_cfn("Org A", "REG-1", KEY), make_cfn("Org A", "REG-1", "other"))

    def test_register_number_does_not_appear_in_cfn(self):
        self.assertNotIn("12345", make_cfn("Org A", "12345", KEY))


class TestSuppression(unittest.TestCase):
    def test_counts_1_to_4_are_hidden_and_0_or_5_plus_are_shown(self):
        counts = pd.DataFrame({"Clients": [0, 1, 4, 5, 30]}, index=list("abcde"))
        mask = suppression_mask(counts)["Clients"].tolist()
        self.assertEqual(mask, [False, True, True, False, False])

    def test_hidden_cells_show_as_less_than_5(self):
        counts = pd.DataFrame({"Clients": [3, 12]}, index=["a", "b"])
        self.assertEqual(suppress(counts)["Clients"].tolist(), ["<5", "12"])

    def test_cells_hidden_only_to_protect_a_neighbour_say_hidden_not_less_than_5(self):
        # "a" is really 3 -> "<5". "c" is 7, hidden so "a" can't be worked out -> "hidden".
        counts = pd.DataFrame({"Clients": [3, 10, 7, 20]}, index=["a", "b", "c", "Total"])
        self.assertEqual(suppress(counts)["Clients"].tolist(), ["<5", "10", "hidden", "20"])

    def test_one_hidden_cell_next_to_a_total_hides_another_cell(self):
        # Without secondary suppression, "a" could be worked out as 20 - 10 - 7 = 3.
        counts = pd.DataFrame({"Clients": [3, 10, 7, 20]}, index=["a", "b", "c", "Total"])
        mask = suppression_mask(counts)["Clients"]
        self.assertTrue(mask["a"])
        self.assertTrue(mask["c"])  # the next smallest cell is hidden too
        self.assertFalse(mask["b"])

    def test_hidden_value_cannot_be_worked_out_in_a_two_way_table(self):
        counts = pd.DataFrame(
            {"F": [2, 10, 12], "M": [8, 9, 17], "Total": [10, 19, 29]},
            index=["18-24", "25-34", "Total"],
        )
        mask = suppression_mask(counts)
        inner = mask.drop(index="Total").drop(columns="Total")
        # Every row and every column that has a hidden cell must have at least two.
        for line in [inner.loc[r] for r in inner.index] + [inner[c] for c in inner.columns]:
            self.assertNotEqual(int(line.sum()), 1)


if __name__ == "__main__":
    unittest.main()
