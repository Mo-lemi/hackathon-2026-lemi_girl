"""Tests for the Step 2 report clean-up: headers, single values, "None" rows, sections,
headline cards and the "How this is counted" sentences."""
import unittest

import pandas as pd

from core.mock_data import generate_records
from core.reports import (COUNT_COL, OVERALL, add_periods, build_report, describe, field_lookup,
                          headline_value, load_intake_config, load_templates)

SAFE_HEADLINE = {"<5", "hidden", "too few", "", "n/a"}  # or a number of 5+, a %, or a range


class ReportCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cfg = load_intake_config()
        cls.cfg = cfg
        cls.fields = field_lookup(cfg)
        cls.templates = load_templates()
        cls.records = add_periods(generate_records(cfg, "test-key"),
                                  cfg["financial_year_start_month"])

    def build(self, template_id, org=None):
        data = self.records if org is None else self.records[self.records["org"] == org]
        return {r["id"]: r for r in build_report(data, self.templates[template_id], self.fields)}


class TestHeaders(ReportCase):
    def test_counts_use_clients_header(self):
        for r in self.build("dsd_quarterly").values():
            if r["type"] == "count" and r["shape"] != "two_way":
                with self.subTest(r["id"]):
                    self.assertEqual(list(r["display"].columns), [COUNT_COL])

    def test_sums_use_total_header(self):
        r = self.build("dsd_quarterly")["children_accompanying"]
        self.assertEqual(list(r["display"].columns), ["Total"])

    def test_single_values_have_no_total_row(self):
        for r in self.build("dsd_quarterly").values():
            if r["shape"] == "single":
                with self.subTest(r["id"]):
                    self.assertEqual(list(r["display"].index), [OVERALL])

    def test_breakdowns_keep_their_total_row(self):
        r = self.build("dsd_quarterly")["referrals_made"]
        self.assertEqual(r["display"].index[-1], "Total")


class TestHideIfZero(ReportCase):
    def test_empty_none_row_is_dropped_from_referrals(self):
        r = self.build("dsd_quarterly")["referrals_made"]
        self.assertNotIn("None", r["display"].index)
        self.assertNotIn("None", self.build("sector_overview")["share_referrals"]["display"].index)

    def test_other_empty_categories_are_kept(self):
        # A real 0 is information ("nobody went to court"), so only "None" style rows go.
        r = self.build("dsd_quarterly", "Org D")["referrals_made"]
        self.assertIn("Thuthuzela Care Centre", r["display"].index)

    def test_none_row_with_clients_is_kept_so_totals_add_up(self):
        template = {"indicators": [{"id": "x", "label": "x", "type": "count", "by": "referred_to"}]}
        r = build_report(self.records, template, self.fields)[0]
        self.assertIn("None", r["display"].index)

    def test_hide_if_zero_is_configurable(self):
        template = {"indicators": [{"id": "x", "label": "x", "type": "count", "by": "referred_to",
                                    "where": [["referred_to", "!=", "Court"]],
                                    "hide_if_zero": ["Court"]}]}
        r = build_report(self.records, template, self.fields)[0]
        self.assertNotIn("Court", r["display"].index)


class TestSectionsAndHeadlines(ReportCase):
    def test_every_report_indicator_has_a_section(self):
        for template_id in ("dsd_quarterly", "donor_results"):
            for r in self.build(template_id).values():
                with self.subTest(r["id"]):
                    self.assertNotEqual(r["section"], "Other")

    def test_missing_section_falls_back_to_other(self):
        self.assertEqual(self.build("sector_overview")["sector_48h"]["section"], "Other")

    def test_dsd_headlines_are_the_four_from_the_brief(self):
        heads = [r["short_label"] for r in self.build("dsd_quarterly").values() if r["headline"]]
        self.assertEqual(heads, ["New clients", "Received counselling",
                                 "Admitted to shelter", "Referrals made"])

    def test_headline_values_are_suppressed_for_every_org_and_quarter(self):
        for org in self.cfg["network_orgs"]:
            org_records = self.records[self.records["org"] == org]
            for q, data in org_records.groupby("quarter"):
                for template_id in ("dsd_quarterly", "donor_results"):
                    for r in build_report(data, self.templates[template_id], self.fields):
                        if not r["headline"]:
                            continue
                        value = headline_value(r)
                        with self.subTest(f"{org} {q} {r['id']} = {value}"):
                            if value in SAFE_HEADLINE or value.endswith(("%", "% or more", "% or less")):
                                continue
                            number = int(value.replace(",", ""))
                            self.assertTrue(number == 0 or number >= 5)  # 0 is safe; 1-4 is not

    def test_headline_is_the_grand_total(self):
        r = self.build("dsd_quarterly")["new_clients"]
        self.assertEqual(headline_value(r), f"{len(self.records):,}")


class TestHowCounted(unittest.TestCase):
    def test_count_with_filter(self):
        ind = {"type": "count", "where": [["services", "contains", "Shelter"]]}
        self.assertEqual(describe(ind), "Records where services include Shelter.")

    def test_sum(self):
        ind = {"type": "sum", "field": "children_accompanying",
               "where": [["services", "contains", "Shelter"]]}
        self.assertEqual(describe(ind), "Sum of children accompanying, for records where "
                                        "services include Shelter.")

    def test_count_with_two_breakdowns(self):
        self.assertEqual(describe({"type": "count", "by": "age_band", "split": "sex"}),
                         "All records, by age band and sex.")

    def test_percent(self):
        ind = {"type": "percent", "numerator_where": [["hours_to_first_service", "<=", 48]]}
        self.assertEqual(describe(ind), "Records where hours to first service is at most 48, "
                                        "as a % of all records.")

    def test_in_operator_lists_the_values(self):
        ind = {"type": "count", "where": [["sex", "in", ["Female", "Male"]]]}
        self.assertEqual(describe(ind), "Records where sex is one of Female or Male.")

    def test_how_key_overrides_the_generated_sentence(self):
        self.assertEqual(describe({"type": "count", "how": "Hand-written."}), "Hand-written.")

    def test_every_template_indicator_gets_a_sentence(self):
        for template in load_templates().values():
            for ind in template["indicators"]:
                with self.subTest(ind["id"]):
                    self.assertTrue(describe(ind).endswith("."))


if __name__ == "__main__":
    unittest.main()
