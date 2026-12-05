"""Tests for core/mock_data.py: each sample organisation's numbers match its story,
and the built-in 48-hour trend goes up. If someone tweaks PROFILES, these say what broke."""
import unittest

from core.mock_data import PROFILES, generate_records, profile_label
from core.reports import add_periods, load_intake_config


def share(series, value):
    return (series == value).mean()


def top_form(group):
    """The form of abuse most clients in this group experienced (a client can have several)."""
    return group["violence_type"].str.split(";").explode().value_counts().index[0]


def service_rate(group, service):
    return group["services"].str.split(";").apply(lambda s: service in s).mean()


class TestProfiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cfg = load_intake_config()
        cls.records = add_periods(generate_records(cfg, "k"), 4)
        cls.org = {name: g for name, g in cls.records.groupby("org")}

    def test_every_sample_org_has_a_profile_and_label(self):
        for org in load_intake_config()["network_orgs"]:
            with self.subTest(org):
                self.assertIn(org, PROFILES)
                self.assertTrue(profile_label(org))
        self.assertIsNone(profile_label("Lerato NGO"))  # registered orgs have none

    def test_sizes_follow_the_shares_and_org_d_is_small(self):
        sizes = self.records["org"].value_counts()
        self.assertEqual(list(sizes.index), ["Org A", "Org B", "Org C", "Org D"])
        self.assertLess(sizes["Org D"], 40)

    def test_org_a_counselling_centre(self):
        a = self.org["Org A"]
        self.assertGreater(service_rate(a, "Counselling"), 0.9)
        self.assertEqual(top_form(a), "Emotional / psychological")

    def test_org_b_shelter_has_most_shelter_clients_and_safety_plans(self):
        b = self.org["Org B"]
        self.assertEqual(top_form(b), "Physical")
        self.assertGreater(service_rate(b, "Shelter"), 0.6)
        shelter = self.records.groupby("org").apply(lambda g: service_rate(g, "Shelter"))
        self.assertEqual(shelter.idxmax(), "Org B")
        plans = self.records.groupby("org")["safety_plan"].apply(lambda s: share(s, "Yes"))
        self.assertEqual(plans.idxmax(), "Org B")

    def test_org_c_legal_support_refers_most_to_saps_and_court(self):
        c = self.org["Org C"]
        self.assertGreater(service_rate(c, "Legal advice"), 0.6)
        referred = self.records.groupby("org")["referred_to"].apply(
            lambda s: s.isin(["SAPS", "Court"]).mean())
        self.assertEqual(referred.idxmax(), "Org C")

    def test_org_d_youth_project(self):
        d = self.org["Org D"]
        self.assertEqual(d["age_band"].value_counts().index[0], "18-24")
        self.assertEqual(top_form(d), "Sexual")


class TestTrend(unittest.TestCase):
    def test_seen_within_48_hours_rises_every_quarter(self):
        records = add_periods(generate_records(load_intake_config(), "k"), 4)
        within_48h = records["wait_for_first_service"].isin(["Same day", "1-2 days"])
        by_quarter = within_48h.groupby(records["quarter"]).mean()
        values = by_quarter.sort_index().tolist()
        self.assertEqual(values, sorted(values))          # never goes down
        self.assertGreater(values[-1] - values[0], 0.15)  # a clear rise, not noise


if __name__ == "__main__":
    unittest.main()
