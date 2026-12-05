"""Tests for core/reports.py: periods, filters, and that NO small number leaves a report.

The safety tests build every template for every organisation and every quarter from the
seeded mock data, so they also cover the smallest groups (Org D is small on purpose).
"""
import re
import unittest

import pandas as pd

from core.anonymise import THRESHOLD
from core.mock_data import generate_records
from core.reports import (add_periods, apply_where, build_report, field_lookup,
                          load_intake_config, load_templates, quarter_months)

SMALL = re.compile(r"^[1-4]$")  # a count of 1-4 written out as text


def small_numbers_in(display):
    """Every cell in a display table that shows a raw count from 1 to 4."""
    return [str(v) for v in display.to_numpy().ravel() if SMALL.match(str(v).strip())]


class TestPeriods(unittest.TestCase):
    def test_dsd_financial_year_starts_in_april(self):
        df = pd.DataFrame({"intake_date": ["2026-04-01", "2026-12-05", "2027-01-15", "2026-03-31"]})
        self.assertEqual(add_periods(df, 4)["quarter"].tolist(),
                         ["2026/27 Q1", "2026/27 Q3", "2026/27 Q4", "2025/26 Q4"])


class TestQuarterMonths(unittest.TestCase):
    def test_each_dsd_quarter_maps_to_its_months(self):
        self.assertEqual(quarter_months("2026/27 Q1"), "Apr–Jun 2026")
        self.assertEqual(quarter_months("2026/27 Q3"), "Oct–Dec 2026")
        self.assertEqual(quarter_months("2026/27 Q4"), "Jan–Mar 2027")


class TestFilters(unittest.TestCase):
    df = pd.DataFrame({"services": ["Counselling;Shelter", "Shelter", ""],
                       "referred_to": ["SAPS", "None", "Court"],
                       "hours": [10, 50, 48]})

    def test_contains_matches_one_option_of_a_multiselect(self):
        self.assertEqual(len(apply_where(self.df, [["services", "contains", "Counselling"]])), 1)
        self.assertEqual(len(apply_where(self.df, [["services", "contains", "Shelter"]])), 2)

    def test_not_equal_and_less_or_equal(self):
        self.assertEqual(len(apply_where(self.df, [["referred_to", "!=", "None"]])), 2)
        self.assertEqual(len(apply_where(self.df, [["hours", "<=", 48]])), 2)

    def test_unknown_operator_is_an_error(self):
        with self.assertRaises(ValueError):
            apply_where(self.df, [["hours", "~", 1]])


class TestNoSmallNumbersLeak(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cfg = load_intake_config()
        cls.fields = field_lookup(cfg)
        cls.templates = load_templates()
        records = add_periods(generate_records(cfg, "test-key"), cfg["financial_year_start_month"])
        # Every slice a user can pick on the Reports page, plus the whole database.
        cls.slices = [("all", records)]
        for org in cfg["network_orgs"]:
            org_records = records[records["org"] == org]
            cls.slices.append((org, org_records))
            for q in org_records["quarter"].unique():
                cls.slices.append((f"{org} {q}", org_records[org_records["quarter"] == q]))
        cls.slices.append(("empty", records.iloc[0:0]))

    def each_count_result(self):
        for name, data in self.slices:
            for template_id, template in self.templates.items():
                for r in build_report(data, template, self.fields):
                    if r["type"] == "count":
                        yield f"{name} / {template_id} / {r['id']}", r

    def test_count_tables_never_show_1_to_4(self):
        for where, r in self.each_count_result():
            with self.subTest(where):
                self.assertEqual(small_numbers_in(r["display"]), [])

    def test_count_charts_never_contain_1_to_4(self):
        for where, r in self.each_count_result():
            with self.subTest(where):
                values = r["chart"].to_numpy().ravel()
                self.assertFalse(((values >= 1) & (values < THRESHOLD)).any())

    def test_excel_export_holds_exactly_the_suppressed_tables(self):
        # The file must show what the page shows: nothing more exact, nothing unsuppressed.
        from io import BytesIO

        from openpyxl import load_workbook

        from core.export import report_to_xlsx
        for name, data in self.slices:
            for template_id, template in self.templates.items():
                results = build_report(data, template, self.fields)
                ws = load_workbook(BytesIO(report_to_xlsx(results, "t", "s"))).active
                cells = [c for row in ws.iter_rows(min_row=5, values_only=True) for c in row[1:]
                         if c is not None]
                # Write every expected cell the way Excel holds it (numbers as numbers).
                expected = []
                for r in results:
                    expected += list(r["display"].columns)
                    for value in r["display"].to_numpy().ravel():
                        v = str(value)
                        if re.match(r"^\d[\d,]*$", v):
                            expected.append(int(v.replace(",", "")))
                        elif re.match(r"^\d+%$", v):
                            expected.append(int(v[:-1]) / 100)
                        else:
                            expected.append(v)
                with self.subTest(f"{name} / {template_id}"):
                    self.assertEqual(cells, [e for e in expected if e != ""])

    def test_less_than_5_label_is_never_a_lie(self):
        # Every "<5" cell must really be 1-4, and every 1-4 must be hidden.
        from core.reports import _drop_empty, _hide, _table
        for name, data in self.slices:
            for template_id, template in self.templates.items():
                for ind, r in zip(template["indicators"], build_report(data, template, self.fields)):
                    if r["type"] != "count":
                        continue
                    raw = _drop_empty(_table(apply_where(data, ind.get("where")), self.fields,
                                             ind.get("by"), ind.get("split")), _hide(ind))
                    for row in raw.index:
                        for col in raw.columns:
                            shown, value = r["display"].at[row, col], raw.at[row, col]
                            with self.subTest(f"{name} / {r['id']} / {row} / {col}"):
                                self.assertEqual(shown == "<5", 1 <= value <= 4)
                                if shown not in ("<5", "hidden"):
                                    self.assertEqual(shown, f"{value:,}")

    def test_every_template_builds_on_empty_data(self):
        empty = self.slices[-1][1]
        for template_id, template in self.templates.items():
            with self.subTest(template_id):
                self.assertEqual(len(build_report(empty, template, self.fields)),
                                 len(template["indicators"]))


if __name__ == "__main__":
    unittest.main()
