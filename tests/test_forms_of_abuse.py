"""Tests for "more than one form of abuse" (day notes, 5 Dec).

A client can tick several forms of abuse, so a table by form of abuse counts some clients in
several rows. The most likely bug is adding those rows up: that would count clients twice.
Main check: the forms-of-abuse table must NEVER show a total bigger than the number of clients.
"""
import unittest

import pandas as pd

from core.mock_data import generate_records
from core.reports import (CLIENTS_ROW, add_periods, apply_where, build_report, describe,
                          field_lookup, load_intake_config, load_templates)


def forms(series):
    """"Physical;Sexual" -> ["Physical", "Sexual"] for every record."""
    return series.fillna("").str.split(";").apply(lambda items: [i for i in items if i])


class FormsCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cfg = load_intake_config()
        cls.cfg = cfg
        cls.fields = field_lookup(cfg)
        cls.templates = load_templates()
        cls.records = add_periods(generate_records(cfg, "test-key"),
                                  cfg["financial_year_start_month"])

    def build(self, template_id, data=None):
        data = self.records if data is None else data
        return {r["id"]: r for r in build_report(data, self.templates[template_id], self.fields)}


class TestConfig(FormsCase):
    def test_forms_of_abuse_is_a_required_tick_all_that_apply_list(self):
        field = self.fields["violence_type"]
        self.assertEqual(field["type"], "multiselect")
        self.assertTrue(field.get("required"))
        self.assertIn("tick all that apply", field["label"])
        self.assertEqual(field["options"], ["Physical", "Sexual", "Emotional / psychological",
                                            "Financial", "Other"])

    def test_no_template_compares_forms_of_abuse_with_equals(self):
        # "==" on "Physical;Sexual" would miss that client: multiselects need "contains".
        for template in self.templates.values():
            for ind in template["indicators"]:
                for name, op, _ in ind.get("where", []) + ind.get("numerator_where", []):
                    if self.fields.get(name, {}).get("type") == "multiselect":
                        with self.subTest(ind["id"]):
                            self.assertIn(op, {"contains", "count >="})


class TestMockData(FormsCase):
    def test_most_clients_have_more_than_one_form(self):
        n_forms = forms(self.records["violence_type"]).str.len()
        self.assertTrue((n_forms >= 1).all())  # everyone has at least one
        self.assertGreater((n_forms >= 2).mean(), 0.5)

    def test_economic_was_renamed_financial(self):
        all_forms = set(forms(self.records["violence_type"]).explode())
        self.assertIn("Financial", all_forms)
        self.assertNotIn("Economic", all_forms)


class TestNoDoubleCounting(FormsCase):
    def check_table(self, display, n_clients):
        self.assertNotIn("Total", display.index)  # no row that adds the rows up
        self.assertEqual(display.index[-1], CLIENTS_ROW)
        self.assertEqual(display.iloc[-1, 0], f"{n_clients:,}")

    def test_total_is_never_bigger_than_the_number_of_clients(self):
        r = self.build("dsd_quarterly")["forms_of_abuse"]
        self.check_table(r["display"], len(self.records))
        # ...while the rows themselves really do add up to more (so there IS overlap to handle).
        rows = r["display"].drop(index=CLIENTS_ROW).iloc[:, 0]
        self.assertGreater(sum(int(v.replace(",", "")) for v in rows if v[0].isdigit()),
                           len(self.records))

    def test_every_org_and_quarter(self):
        for (org, quarter), data in self.records.groupby(["org", "quarter"]):
            with self.subTest(org=org, quarter=quarter):
                display = self.build("dsd_quarterly", data)["forms_of_abuse"]["display"]
                bottom = display.iloc[-1, 0]
                if bottom not in {"<5", "hidden"}:
                    self.assertEqual(int(bottom.replace(",", "")), len(data))

    def test_each_row_counts_clients_who_experienced_that_form(self):
        display = self.build("dsd_quarterly")["forms_of_abuse"]["display"]
        expected = forms(self.records["violence_type"]).apply(lambda f: "Physical" in f).sum()
        self.assertEqual(display.loc["Physical"].iloc[0], f"{expected:,}")

    def test_services_table_counts_each_client_once_too(self):
        self.check_table(self.build("donor_results")["services_delivered"]["display"],
                         len(self.records))

    def test_sector_share_is_a_percent_of_clients(self):
        r = self.build("sector_overview")["share_violence_type"]
        self.assertTrue(r["multi"])
        self.assertEqual(r["display"].loc[CLIENTS_ROW].iloc[0], "100%")
        self.assertNotIn(CLIENTS_ROW, r["chart"].index)
        self.assertGreater(r["chart"].iloc[:, 0].sum(), 100)  # rows overlap, so more than 100%

    def test_single_select_breakdowns_keep_a_total_row_that_adds_up(self):
        r = self.build("dsd_quarterly")["referrals_made"]
        self.assertEqual(r["display"].index[-1], "Total")
        self.assertFalse(r["multi"])


class TestMoreThanOneForm(FormsCase):
    def test_count_at_least_operator(self):
        df = pd.DataFrame({"violence_type": ["Physical;Sexual", "Physical", "", None]})
        self.assertEqual(len(apply_where(df, [["violence_type", "count >=", 2]])), 1)
        self.assertEqual(len(apply_where(df, [["violence_type", "count >=", 1]])), 2)

    def test_percent_matches_a_manual_count(self):
        n_forms = forms(self.records["violence_type"]).str.len()
        expected = f"{(n_forms >= 2).mean() * 100:.0f}%"
        for template_id, ind_id in [("dsd_quarterly", "more_than_one_form"),
                                    ("sector_overview", "sector_more_than_one_form")]:
            with self.subTest(template_id):
                row = self.build(template_id)[ind_id]["display"].iloc[-1]
                self.assertEqual(row["%"], expected)
                self.assertEqual(row["Out of"], f"{len(self.records):,}")

    def test_small_groups_are_still_suppressed(self):
        tiny = self.records.head(3)
        row = self.build("dsd_quarterly", tiny)["more_than_one_form"]["display"].iloc[-1]
        self.assertEqual(row["%"], "too few")
        self.assertEqual(row["Out of"], "<5")

    def test_it_stays_off_the_higher_is_better_trend(self):
        r = self.build("sector_overview")["sector_more_than_one_form"]
        self.assertFalse(r["trend"])

    def test_how_counted_sentence(self):
        ind = {"type": "percent", "numerator_where": [["violence_type", "count >=", 2]]}
        self.assertEqual(describe(ind), "Records where at least 2 violence type options are "
                                        "ticked, as a % of all records.")


if __name__ == "__main__":
    unittest.main()
