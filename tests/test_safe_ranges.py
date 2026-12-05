"""Tests for percentages: a hidden % becomes a SAFE RANGE ("80% or more") where possible.

Example from the demo (Org B, Oct-Dec): 18 of 21 clients seen within 48 hours. Showing "86%"
would tell anyone that exactly 3 were NOT, a group under 5. So it shows "80% or more":
the true % is at least (21 - 4) / 21 = 81%, rounded down to 80.
"""
import unittest

import pandas as pd

from core.reports import TOO_FEW, build_report

FIELDS = {"ok": {"name": "ok", "type": "select", "options": ["Yes", "No"]},
          "group": {"name": "group", "type": "select", "options": ["A", "B"]}}


def records(rows):
    """rows: list of (group, ok) pairs -> a records table."""
    return pd.DataFrame(rows, columns=["group", "ok"])


def percent(df, by=None):
    ind = {"id": "x", "label": "x", "type": "percent", "numerator_where": [["ok", "==", "Yes"]]}
    if by:
        ind["by"] = by
    return build_report(df, {"indicators": [ind]}, FIELDS)[0]


class TestSafeRanges(unittest.TestCase):
    def test_few_did_not_shows_a_lower_bound(self):
        r = percent(records([("A", "Yes")] * 18 + [("A", "No")] * 3))
        row = r["display"].iloc[-1]
        self.assertEqual(row["%"], "80% or more")
        self.assertEqual(row["Clients"], "17 or more")
        self.assertEqual(row["Out of"], "21")
        self.assertTrue(r["chart"].isna().all().all())  # no exact % leaks into charts

    def test_few_did_shows_an_upper_bound(self):
        row = percent(records([("A", "Yes")] * 2 + [("A", "No")] * 19))["display"].iloc[-1]
        self.assertEqual(row["%"], "20% or less")  # at most 4 of 21 = 19%
        self.assertEqual(row["Clients"], "<5")

    def test_ranges_are_always_true(self):
        for d in range(5, 60):
            for n in range(0, d + 1):
                shown = percent(records([("A", "Yes")] * n + [("A", "No")] * (d - n)))
                pct = shown["display"].iloc[-1]["%"]
                true = n / d * 100
                with self.subTest(n=n, d=d, shown=pct):
                    if pct.endswith("% or more"):
                        self.assertGreaterEqual(true, int(pct.split("%")[0]))
                    elif pct.endswith("% or less"):
                        self.assertLessEqual(true, int(pct.split("%")[0]))
                    elif pct.endswith("%"):  # exact: both groups must be 0 or 5+
                        self.assertTrue(n == 0 or n >= 5)
                        self.assertTrue(d - n == 0 or d - n >= 5)

    def test_under_5_clients_is_too_few(self):
        row = percent(records([("A", "Yes")] * 3))["display"].iloc[-1]
        self.assertEqual(row["%"], TOO_FEW)
        self.assertEqual(row["Out of"], "<5")

    def test_both_groups_small_is_too_few(self):
        row = percent(records([("A", "Yes")] * 4 + [("A", "No")] * 4))["display"].iloc[-1]
        self.assertEqual(row["%"], TOO_FEW)

    def test_no_clients_at_all_still_gives_one_empty_row(self):
        row = percent(records([]))["display"].iloc[-1]  # a new org with no records yet
        self.assertEqual((row["%"], row["Out of"]), ("", "0"))

    def test_rows_with_no_clients_are_left_out(self):
        r = percent(records([("A", "Yes")] * 10 + [("A", "No")] * 10), by="group")
        self.assertEqual(list(r["display"].index), ["A", "Total"])

    def test_a_hidden_row_cannot_be_worked_out_from_the_total(self):
        # Group A: 8 did, 2 did not (2 must stay hidden). Group B: 30 did, 10 did not.
        # If B and the Total were exact, A's "did not" = (50 - 38) - 10 = 2. So the Total
        # row must not be exact either.
        df = records([("A", "Yes")] * 8 + [("A", "No")] * 2 + [("B", "Yes")] * 30 + [("B", "No")] * 10)
        d = percent(df, by="group")["display"]
        self.assertEqual(d.loc["A", "%"], "60% or more")
        exact = [r for r in ("B", "Total") if d.loc[r, "Clients"][0].isdigit()
                 and "or" not in d.loc[r, "Clients"]]
        self.assertLess(len(exact), 2, d)


class TestPeopleSums(unittest.TestCase):
    """A sum that counts people (children into shelter) follows the "<5" rule itself."""
    fields = {"services": {"name": "services", "type": "multiselect", "options": ["Shelter"]}}

    def build(self, children, people):
        df = pd.DataFrame({"services": ["Shelter"] * len(children), "kids": children})
        ind = {"id": "x", "label": "x", "type": "sum", "field": "kids", "people": people}
        return build_report(df, {"indicators": [ind]}, self.fields)[0]["display"].iloc[-1, 0]

    def test_one_child_from_five_clients_is_hidden(self):
        self.assertEqual(self.build([0, 0, 0, 1, 0], people=True), "<5")

    def test_a_sum_that_is_not_people_is_not(self):
        self.assertEqual(self.build([0, 0, 0, 1, 0], people=False), "1")

    def test_fewer_than_5_clients_is_still_hidden(self):
        self.assertEqual(self.build([3, 4], people=True), "hidden")

    def test_big_sums_show(self):
        self.assertEqual(self.build([2, 2, 1, 0, 3], people=True), "8")


class TestWording(unittest.TestCase):
    def test_caption_under_a_single_percent(self):
        from core.reports import percent_caption
        cases = {("80% or more", "17 or more"): "All but fewer than 5 of 21 clients",
                 ("20% or less", "<5"): "Fewer than 5 of 21 clients",
                 ("86%", "18"): "18 of 21 clients"}
        for (pct, clients), expected in cases.items():
            row = pd.Series({"%": pct, "Clients": clients, "Out of": "21"})
            self.assertEqual(percent_caption(row), expected)

    def test_has_hidden(self):
        from core.reports import has_hidden
        self.assertTrue(has_hidden({"display": pd.DataFrame({"c": ["hidden", "<5"]})}))
        self.assertFalse(has_hidden({"display": pd.DataFrame({"c": ["12", "<5"]})}))


if __name__ == "__main__":
    unittest.main()
