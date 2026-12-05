"""Tests for which periods each report can be built for (template key `periods`)."""
import unittest
from datetime import date

import pandas as pd

from core.reports import (ALL_PERIODS, add_periods, describe_period, filter_period,
                          load_templates, period_options)

DEC_2026 = date(2026, 12, 5)


def records(*dates):
    return add_periods(pd.DataFrame({"intake_date": list(dates)}), 4)


class TestPeriodOptions(unittest.TestCase):
    df = records("2026-02-10", "2026-05-01", "2026-11-20")

    def test_quarters_only_latest_first(self):
        self.assertEqual(period_options(self.df, ["quarter"], today=DEC_2026),
                         ["2026/27 Q3", "2026/27 Q1", "2025/26 Q4"])

    def test_years_say_full_year_only_once_the_year_has_ended(self):
        self.assertEqual(period_options(self.df, ["year"], today=DEC_2026),
                         ["2026/27 so far", "2025/26 full year"])
        self.assertEqual(period_options(self.df, ["year"], today=date(2027, 4, 1)),
                         ["2027/28 so far", "2026/27 full year", "2025/26 full year"])
        self.assertEqual(period_options(self.df, ["year"], today=date(2027, 3, 31)),
                         ["2026/27 so far", "2025/26 full year"])

    def test_all_periods_only_when_asked_for(self):
        self.assertNotIn(ALL_PERIODS, period_options(self.df, ["quarter", "year"], today=DEC_2026))
        self.assertEqual(period_options(self.df, ["all"], today=DEC_2026), [ALL_PERIODS])

    def test_current_quarter_is_listed_even_with_no_records(self):
        empty = records("2026-01-01").iloc[0:0]
        self.assertEqual(period_options(empty, ["quarter", "year"], today=DEC_2026),
                         ["2026/27 Q3", "2026/27 so far"])


class TestFilterAndDescribe(unittest.TestCase):
    df = records("2026-02-10", "2026-05-01", "2026-11-20")

    def test_filter(self):
        self.assertEqual(len(filter_period(self.df, "2026/27 Q3")), 1)
        self.assertEqual(len(filter_period(self.df, "2026/27 so far")), 2)
        self.assertEqual(len(filter_period(self.df, "2025/26 full year")), 1)
        self.assertEqual(len(filter_period(self.df, ALL_PERIODS)), 3)

    def test_describe(self):
        self.assertEqual(describe_period("2026/27 Q3"), "2026/27 Q3 (Oct–Dec 2026)")
        self.assertEqual(describe_period("2025/26 full year"),
                         "2025/26 full year (Apr 2025–Mar 2026)")
        self.assertEqual(describe_period("2026/27 so far"), "2026/27 so far (from Apr 2026)")


class TestTemplates(unittest.TestCase):
    def test_each_report_allows_the_right_periods(self):
        t = load_templates()
        self.assertEqual(t["dsd_quarterly"]["periods"], ["quarter"])
        self.assertEqual(t["donor_results"]["periods"], ["quarter", "year"])
        self.assertIn("all", t["sector_overview"]["periods"])


if __name__ == "__main__":
    unittest.main()
