"""Tests for the Sector Dashboard's "Show trend for" chart (one intake field at a time)."""
import unittest

from core.anonymise import THRESHOLD
from core.mock_data import generate_records
from core.reports import (add_periods, field_lookup, load_intake_config, load_templates,
                          share_trend)


class TestShareTrend(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cfg = load_intake_config()
        cls.fields = field_lookup(cfg)
        cls.records = add_periods(generate_records(cfg, "k"), 4)
        cls.trend_fields = dict(load_templates()["sector_overview"]["trend_fields"])

    def test_offered_fields_exist_and_exclude_area_sex_and_disability(self):
        for field in self.trend_fields:
            self.assertIn(field, self.fields)
        for risky in ("area", "sex", "disability"):
            self.assertNotIn(risky, self.trend_fields)

    def test_one_row_per_quarter_one_line_per_option(self):
        trend = share_trend(self.records, "age_band", self.fields)
        self.assertEqual(list(trend.index), sorted(self.records["quarter"].unique()))
        self.assertEqual(list(trend.columns), self.fields["age_band"]["options"])

    def test_no_none_line_for_referrals(self):
        self.assertNotIn("None", share_trend(self.records, "referred_to", self.fields).columns)

    def test_small_groups_are_gaps_not_numbers(self):
        # Rebuild the raw counts and check every group of 1-4 clients is a gap.
        for field in self.trend_fields:
            trend = share_trend(self.records, field, self.fields)
            for quarter, data in self.records.groupby("quarter"):
                picked = data[field].fillna("").str.split(";")
                for option in trend.columns:
                    n = picked.apply(lambda items: option in items).sum()
                    with self.subTest(field=field, quarter=quarter, option=option, n=n):
                        if 0 < n < THRESHOLD:
                            self.assertTrue(trend.isna().loc[quarter, option])
                        elif not trend.isna().loc[quarter, option]:
                            self.assertAlmostEqual(trend.loc[quarter, option],
                                                   round(n / len(data) * 100, 1))

    def test_forms_of_abuse_lines_add_up_to_more_than_100(self):
        trend = share_trend(self.records, "violence_type", self.fields)
        self.assertTrue((trend.sum(axis=1) > 100).all())


if __name__ == "__main__":
    unittest.main()
