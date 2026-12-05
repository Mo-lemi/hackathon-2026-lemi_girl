"""App tests: open the real app (app.py) headless with Streamlit's AppTest and click through it.

- The database is pointed at a temporary file, so tests never touch the demo data in data/.
- The tests set their own secrets (key + org passwords), so they don't depend on your
  .streamlit/secrets.toml.
"""
import tempfile
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

from core import auth, storage
from core.reports import add_periods

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["views/1_Intake.py", "views/2_Reports.py", "views/3_Sector_Dashboard.py",
         "views/4_Find_a_case.py"]
SECRETS = {"CFN_SECRET_KEY": "test-key"}
PASSWORD = "password1"


def fill_intake(at, register="MY-REGISTER-777"):
    """Pick the first option in every dropdown and tick-box list on the Intake form, and type a
    register number."""
    at.text_input[0].input(register)
    for box in at.main.selectbox:
        box.select(box.options[0])
    for box in at.main.multiselect:
        box.select(box.options[0])


class AppTestCase(unittest.TestCase):
    register_as = "Lerato NGO"  # None = stay on the sign-in page

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.real_db = storage.DB_PATH
        storage.DB_PATH = Path(self.tmp.name) / "test.db"
        self.at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)
        self.at.secrets.update(SECRETS)
        self.at.run()
        self.assertFalse(self.at.exception, self.at.exception)
        if self.register_as:
            self.register(self.register_as)

    def tearDown(self):
        storage.DB_PATH = self.real_db
        self.tmp.cleanup()

    # Sign-in page inputs: 0 name, 1 password (Sign in tab); 2 name, 3 password, 4 again (Register).
    def register(self, name, password=PASSWORD, confirm=None):
        self.at.text_input[2].input(name)
        self.at.text_input[3].input(password)
        self.at.text_input[4].input(confirm if confirm is not None else password)
        self.at.button[1].click().run()
        self.assertFalse(self.at.exception, self.at.exception)

    def sign_in(self, name, password=PASSWORD):
        self.at.text_input[0].input(name)
        self.at.text_input[1].input(password)
        self.at.button[0].click().run()
        self.assertFalse(self.at.exception, self.at.exception)

    def sign_out(self):
        self.at.sidebar.button[0].click().run()  # "Sign out" is the first sidebar button

    def on_sign_in_page(self):
        return [t.label for t in self.at.tabs] == ["Sign in", "Register a new organisation"]

    def open(self, page):
        self.at.switch_page(page).run()
        self.assertFalse(self.at.exception, (page, self.at.exception))

    def sidebar_button(self, label):
        return next(b for b in self.at.sidebar.button if b.label == label)

    def load_sample(self):
        self.sidebar_button("Load sample history").click().run()
        self.assertFalse(self.at.exception, self.at.exception)


class TestSignInPage(AppTestCase):
    register_as = None

    def test_app_opens_on_sign_in_with_no_menu(self):
        self.assertTrue(self.on_sign_in_page())
        self.assertEqual(len(self.at.sidebar.expander), 0)

    def test_page_lists_no_organisations_and_no_demo_password(self):
        storage.add_org("Secret Shelter", *auth.hash_password(PASSWORD))
        self.at.run()
        self.assertEqual(len(self.at.selectbox), 0)  # names are typed, never listed
        page_text = " ".join(e.value for e in list(self.at.main.markdown) + list(self.at.main.caption))
        self.assertNotIn("Secret Shelter", page_text)
        self.assertNotIn("demo", page_text.lower())

    def test_other_pages_cannot_be_opened_before_sign_in(self):
        for page in PAGES:
            with self.subTest(page):
                with self.assertRaises(Exception):  # the page isn't registered, so it can't run
                    self.at.switch_page(page).run()

    def test_register_signs_you_in(self):
        self.register("Lerato NGO")
        self.assertEqual(self.at.title[0].value, "Khepcha")
        self.assertIn("Lerato NGO", self.at.sidebar.caption[0].value)

    def test_registration_errors_are_shown(self):
        self.register("Lerato NGO", "short")
        self.assertIn("at least", self.at.error[0].value)
        self.register("Lerato NGO", PASSWORD, "different1")
        self.assertIn("don't match", self.at.error[0].value)
        self.assertTrue(self.on_sign_in_page())

    def test_wrong_password_is_refused(self):
        storage.add_org("Lerato NGO", *auth.hash_password(PASSWORD))
        self.sign_in("Lerato NGO", "wrong-password")
        self.assertEqual(len(self.at.error), 1)
        self.assertTrue(self.on_sign_in_page())

    def test_sample_orgs_sign_in_with_the_demo_password_only(self):
        self.sign_in("Org A", PASSWORD)
        self.assertEqual(len(self.at.error), 1)
        self.sign_in("org a", "demo")
        self.assertIn("Org A", self.at.sidebar.caption[0].value)
        self.assertIn("counselling centre", self.at.sidebar.caption[0].value)
        mine = (storage.load_records()["org"] == "Org A").sum()
        self.assertEqual(self.at.metric[0].value, f"{mine:,}")  # it already has history
        self.assertNotIn("Load sample history", [b.label for b in self.at.sidebar.button])

    def test_sample_org_names_cannot_be_registered(self):
        self.register("ORG B")
        self.assertIn("already registered", self.at.error[0].value)


class TestSignOut(AppTestCase):
    def test_sign_out_then_back_in(self):
        self.sign_out()
        self.assertTrue(self.on_sign_in_page())
        self.assertEqual(len(self.at.sidebar.expander), 0)
        self.sign_in("lerato ngo")  # any letter case
        self.assertIn("Lerato NGO", self.at.sidebar.caption[0].value)


class TestNavigation(AppTestCase):
    def test_every_page_opens_without_errors(self):
        for page in PAGES + ["home.py"]:
            with self.subTest(page):
                self.open(page)

    def test_sidebar_has_safety_notes_and_demo_tools_on_every_page(self):
        for page in ["home.py"] + PAGES:
            with self.subTest(page):
                self.open(page)
                labels = [e.label for e in self.at.sidebar.expander]
                self.assertEqual(labels, ["How survivor data is protected", "Demo tools"])

    def test_no_warning_banners(self):
        for page in ["home.py"] + PAGES:
            with self.subTest(page):
                self.open(page)
                self.assertEqual(len(self.at.warning), 0)

    def test_new_org_starts_empty_with_a_hint(self):
        self.assertEqual(self.at.metric[0].value, "0")
        self.assertIn("Load sample history", self.at.info[0].value)

    def test_load_sample_history_once(self):
        self.load_sample()
        self.assertEqual(self.at.metric[0].value, "150")  # Home shows it straight away
        labels = [b.label for b in self.at.sidebar.button]
        self.assertNotIn("Load sample history", labels)  # can't load twice

    def test_reset_wipes_registered_orgs_and_signs_out(self):
        self.sidebar_button("Reset demo data").click().run()
        self.assertFalse(self.at.exception, self.at.exception)
        self.assertTrue(self.on_sign_in_page())
        self.assertIsNone(storage.get_org("Lerato NGO"))


class TestIntake(AppTestCase):
    def test_no_organisation_box_and_dropdowns_start_empty(self):
        self.open("views/1_Intake.py")
        labels = [box.label for box in self.at.main.selectbox]
        self.assertNotIn("Organisation", labels)
        self.assertTrue(all(box.value is None for box in self.at.main.selectbox))

    def test_case_is_saved_under_the_signed_in_org_and_register_number_is_not_stored(self):
        self.open("views/1_Intake.py")
        before = len(storage.load_records())
        fill_intake(self.at)
        self.at.button[0].click().run()  # the form's "Save case" button
        self.assertFalse(self.at.exception, self.at.exception)

        self.assertIn("CFN-", self.at.success[0].value)
        records = storage.load_records()
        self.assertEqual(len(records), before + 1)
        self.assertEqual(records.iloc[-1]["org"], "Lerato NGO")
        self.assertNotIn("MY-REGISTER-777", records.astype(str).to_string().upper())

    def test_form_is_empty_again_after_a_successful_save(self):
        self.open("views/1_Intake.py")
        fill_intake(self.at)
        self.at.button[0].click().run()
        self.assertTrue(all(box.value is None for box in self.at.main.selectbox))
        self.assertEqual(self.at.text_input[0].value, "")

    def test_empty_register_number_shows_an_error_and_saves_nothing(self):
        self.open("views/1_Intake.py")
        before = len(storage.load_records())
        self.at.button[0].click().run()
        self.assertEqual(len(self.at.error), 1)
        self.assertEqual(len(storage.load_records()), before)

    def test_unanswered_dropdown_is_named_saves_nothing_and_keeps_the_answers(self):
        self.open("views/1_Intake.py")
        before = len(storage.load_records())
        fill_intake(self.at)
        label = self.at.main.selectbox[1].label
        self.at.main.selectbox[1].set_value(None)  # leave one question unanswered
        self.at.button[0].click().run()
        self.assertEqual(len(self.at.error), 1)
        self.assertIn(label, self.at.error[0].value)
        self.assertEqual(len(storage.load_records()), before)
        self.assertIsNotNone(self.at.main.selectbox[0].value)  # earlier answers are kept

    def test_enter_does_not_save_the_form(self):
        # The Enter setting lives in the browser, so AppTest can't press Enter: check the page
        # asks for it. (Pressing Enter used to send a half-filled form.)
        self.assertIn("enter_to_submit=False", (ROOT / "views/1_Intake.py").read_text(encoding="utf-8"))

    def test_date_can_go_back_at_most_a_year(self):
        from datetime import date, timedelta
        self.open("views/1_Intake.py")
        self.assertEqual(self.at.date_input[0].proto.min,
                         (date.today() - timedelta(days=365)).isoformat())

    def test_no_bed_nights_box_on_intake(self):
        self.open("views/1_Intake.py")
        self.assertNotIn("bed-nights", " ".join(n.label for n in self.at.number_input).lower())

    def test_wait_time_is_a_dropdown(self):
        self.open("views/1_Intake.py")
        box = next(b for b in self.at.main.selectbox if b.label.startswith("How long"))
        self.assertEqual(box.options, ["Same day", "1-2 days", "3-7 days", "More than a week"])
        self.assertNotIn("Hours", " ".join(n.label for n in self.at.number_input))

    def test_a_failed_save_shows_a_friendly_error_and_keeps_the_answers(self):
        from unittest import mock
        self.open("views/1_Intake.py")
        fill_intake(self.at)
        with mock.patch.object(storage, "add_record", side_effect=OSError("disk full")):
            self.at.button[0].click().run()
        self.assertFalse(self.at.exception, self.at.exception)  # no raw Python error
        self.assertEqual(len(self.at.error), 1)
        self.assertIn("could not be saved", self.at.error[0].value)
        self.assertNotIn("disk full", self.at.error[0].value)  # no technical details shown
        self.assertIsNotNone(self.at.main.selectbox[0].value)  # answers kept
        self.assertEqual(len(self.at.success), 0)

    def test_forms_of_abuse_takes_several_and_must_have_one(self):
        self.open("views/1_Intake.py")
        before = len(storage.load_records())
        fill_intake(self.at)
        box = next(b for b in self.at.main.multiselect if b.label.startswith("Forms of abuse"))
        box.set_value([])  # nothing ticked
        self.at.button[0].click().run()
        self.assertEqual(len(self.at.error), 1)
        self.assertIn("Forms of abuse", self.at.error[0].value)
        self.assertEqual(len(storage.load_records()), before)

        box = next(b for b in self.at.main.multiselect if b.label.startswith("Forms of abuse"))
        box.set_value(["Physical", "Financial"])
        self.at.button[0].click().run()
        self.assertFalse(self.at.error)
        self.assertEqual(storage.load_records().iloc[-1]["violence_type"], "Physical;Financial")


class TestFindACase(AppTestCase):
    def save_case(self, register="MY-REGISTER-777"):
        self.open("views/1_Intake.py")
        fill_intake(self.at, register)
        self.at.button[0].click().run()
        return self.at.success[0].value.split("**")[1]  # the CFN shown after saving

    def find(self, query):
        self.open("views/4_Find_a_case.py")
        self.at.text_input[0].input(query)
        self.at.button[0].click().run()
        self.assertFalse(self.at.exception, self.at.exception)

    def test_a_saved_case_is_found_by_register_number_and_by_cfn(self):
        cfn = self.save_case()
        for query in ["MY-REGISTER-777", cfn]:
            with self.subTest(query):
                self.find(query)
                self.assertIn(cfn, self.at.success[0].value)
                self.assertEqual(len(self.at.table), 1)
                self.assertNotIn("MY-REGISTER-777", self.at.table[0].value.to_string())

    def test_search_box_clears_after_searching(self):
        # Clearing happens in the browser, so AppTest can't see it: check the page asks for it.
        page = (ROOT / "views/4_Find_a_case.py").read_text(encoding="utf-8")
        self.assertIn("clear_on_submit=True", page)

    def test_unknown_number_says_not_found(self):
        self.find("NOT-A-REAL-NUMBER")
        self.assertEqual(len(self.at.warning), 1)
        self.assertEqual(len(self.at.table), 0)

    def test_another_organisation_cannot_find_it(self):
        cfn = self.save_case()
        self.sign_out()
        self.register("Other NGO")
        for query in ["MY-REGISTER-777", cfn]:
            with self.subTest(query):
                self.find(query)
                self.assertEqual(len(self.at.table), 0)

    def test_page_lists_no_clients_before_a_search(self):
        self.save_case()
        self.open("views/4_Find_a_case.py")
        self.assertEqual(len(self.at.table), 0)


class TestReports(AppTestCase):
    def test_no_organisation_box_and_nothing_built_until_both_are_chosen(self):
        self.open("views/2_Reports.py")
        self.assertEqual([box.label for box in self.at.selectbox], ["Report", "Reporting period"])
        self.assertEqual([box.value for box in self.at.selectbox], [None, None])
        self.assertEqual(len(self.at.table), 0)
        self.assertIn("Choose a report", self.at.main.caption[-1].value)
        self.at.selectbox[0].select(self.at.selectbox[0].options[0]).run()  # one is not enough
        self.assertEqual(len(self.at.table), 0)

    def pick(self, template_id, period_index=0):
        """Choose a report, then (once its periods are listed) a period."""
        self.at.selectbox[0].select(template_id).run()
        box = self.at.selectbox[1]
        box.select(box.options[period_index]).run()
        return box.options

    def test_period_box_waits_for_a_report(self):
        self.open("views/2_Reports.py")
        self.assertTrue(self.at.selectbox[1].disabled)

    def test_dsd_report_is_quarters_only_latest_first(self):
        self.load_sample()
        self.open("views/2_Reports.py")
        options = self.pick("dsd_quarterly")
        self.assertTrue(all(" Q" in o for o in options), options)
        self.assertEqual(options, sorted(options, reverse=True))
        self.assertNotIn("All periods", options)

    def test_donor_report_adds_financial_years_but_not_all_periods(self):
        self.load_sample()
        self.open("views/2_Reports.py")
        options = self.pick("donor_results")
        years = [o for o in options if " Q" not in o]
        self.assertTrue(years)
        self.assertTrue(all(o.endswith(("full year", "so far")) for o in years), years)
        self.assertNotIn("All periods", options)

    def test_report_uses_only_the_signed_in_orgs_records(self):
        self.load_sample()
        self.sign_out()
        self.register("Second NGO")  # a second org with no records at all
        for org in ["Second NGO", "Lerato NGO"]:
            with self.subTest(org):
                if org != "Second NGO":
                    self.sign_out()
                    self.sign_in(org)
                self.open("views/2_Reports.py")
                period = self.pick("dsd_quarterly")[0]  # the latest quarter
                self.assertFalse(self.at.exception, self.at.exception)
                records = add_periods(storage.load_records(), 4)
                expected = ((records["org"] == org) & (records["quarter"] == period)).sum()
                line = self.at.main.caption[0].value
                self.assertIn(f"captured by **{org}**", line)
                self.assertIn(f"Built from **{expected:,}** intake records", line)

    def test_every_template_renders(self):
        self.load_sample()
        self.open("views/2_Reports.py")
        for template in self.at.selectbox[0].options:
            with self.subTest(template):
                self.pick(template)
                self.assertFalse(self.at.exception, self.at.exception)
                self.assertGreater(len(self.at.table), 0)

    def test_summary_cards_show_the_headline_indicators_safely(self):
        from core.reports import load_templates
        self.load_sample()
        self.open("views/2_Reports.py")
        for template_id, template in load_templates().items():
            if template_id == "sector_overview":
                continue
            expected = [i["short_label"] for i in template["indicators"] if i.get("headline")]
            with self.subTest(template_id):
                self.pick(template_id)
                summary = list(self.at.metric)[:len(expected)]  # the summary row comes first
                self.assertEqual([m.label for m in summary], expected)
                for m in self.at.metric:  # summary cards AND single-number cards
                    self.assertFalse(m.value.strip() in {"1", "2", "3", "4"}, m.value)

    def test_report_is_a_grid_of_cards_with_how_counted(self):
        from core.reports import load_templates
        self.load_sample()
        self.open("views/2_Reports.py")
        self.pick("dsd_quarterly")
        indicators = load_templates()["dsd_quarterly"]["indicators"]
        tables = [i for i in indicators if i.get("by")]
        self.assertEqual(len(self.at.table), len(tables))  # single values are big numbers
        captions = " ".join(c.value for c in self.at.main.caption)
        self.assertIn("Records where services include Shelter.", captions)
        for t in self.at.table:  # every table cell is safe
            for value in t.value.to_numpy().ravel():
                self.assertNotIn(str(value).strip(), {"1", "2", "3", "4"})

    def test_download_is_an_excel_file(self):
        self.load_sample()
        self.open("views/2_Reports.py")
        options = self.pick("donor_results")
        self.pick("donor_results", options.index(next(o for o in options if " Q" not in o)))
        self.assertFalse(self.at.exception, self.at.exception)  # a financial year builds too
        self.assertEqual(self.at.get("download_button")[0].proto.label, "Download")

    def test_new_org_with_no_records_still_builds_a_report(self):
        self.open("views/2_Reports.py")
        self.pick("dsd_quarterly")  # the current quarter is listed even with no records
        self.assertFalse(self.at.exception, self.at.exception)
        self.assertEqual([m.value for m in list(self.at.metric)[:4]], ["0", "0", "0", "0"])

    def test_no_developer_text_on_the_page(self):
        self.open("views/2_Reports.py")
        page_text = " ".join(m.value for m in self.at.markdown)
        self.assertNotIn("report_templates.toml", page_text)
        self.assertNotIn("placeholder", " ".join(self.at.selectbox[0].options).lower())


class TestSectorDashboard(AppTestCase):
    def test_waits_for_a_period_then_shows_charts(self):
        self.open("views/3_Sector_Dashboard.py")
        self.assertIsNone(self.at.selectbox[0].value)
        self.assertIn("Choose a period", self.at.main.caption[-1].value)
        self.at.selectbox[0].select("All periods").run()
        self.assertFalse(self.at.exception, self.at.exception)
        self.assertGreater(len(self.at.metric), 0)
        self.assertIn("Sector-wide insights", self.at.main.caption[0].value)
        self.assertNotIn("organisations", self.at.main.caption[0].value)

    def test_trend_uses_short_names_and_explains_itself(self):
        self.open("views/3_Sector_Dashboard.py")
        self.at.selectbox[0].select("All periods").run()
        captions = " ".join(c.value for c in self.at.main.caption)
        self.assertIn("all quarters", captions)
        # The line chart's data uses the short labels, so the legend isn't cut off.
        from core.reports import load_templates
        shorts = {i.get("short_label") for i in load_templates()["sector_overview"]["indicators"]
                  if i["type"] == "percent" and i.get("trend", True)}
        self.assertEqual(shorts, {"Seen within 48 hours", "Has a safety plan"})

    def test_show_trend_for_dropdown(self):
        self.open("views/3_Sector_Dashboard.py")
        self.at.selectbox[0].select("All periods").run()
        box = next(b for b in self.at.selectbox if b.label == "Show trend for")
        self.assertEqual(box.value, "violence_type")  # starts on Forms of abuse, no empty chart
        from core.reports import load_templates
        for field, _ in load_templates()["sector_overview"]["trend_fields"]:
            with self.subTest(field):
                box.select(field).run()
                self.assertFalse(self.at.exception, self.at.exception)
                box = next(b for b in self.at.selectbox if b.label == "Show trend for")
        captions = " ".join(c.value for c in self.at.main.caption)
        self.assertIn("fewer than 5 clients in that group", captions)

    def test_more_than_one_form_is_a_metric_but_not_on_the_trend(self):
        self.open("views/3_Sector_Dashboard.py")
        self.at.selectbox[0].select("All periods").run()
        labels = [m.label for m in self.at.metric]
        self.assertIn("% of clients experiencing more than one form of abuse", labels)
        captions = " ".join(c.value for c in self.at.main.caption)
        self.assertIn("add up to more than 100%", captions)


class TestStorage(AppTestCase):
    def test_database_is_rebuilt_when_the_org_list_changes(self):
        from core.reports import load_intake_config
        cfg = load_intake_config()
        storage.reset_db()
        storage.init_db(dict(cfg, network_orgs=["Old org"]), "k")
        self.assertEqual(set(storage.load_records()["org"]), {"Old org"})
        storage.init_db(cfg, "k")  # new org names in the config -> fresh mock data
        self.assertEqual(set(storage.load_records()["org"]), set(cfg["network_orgs"]))


class TestMockVersion(AppTestCase):
    register_as = None

    def test_database_rebuilds_when_the_mock_data_version_changes(self):
        import sqlite3
        from core.reports import load_intake_config
        cfg = load_intake_config()
        storage.add_org("Lerato NGO", *auth.hash_password(PASSWORD))
        storage.add_sample_history(cfg, "k", "Lerato NGO")
        conn = sqlite3.connect(storage.DB_PATH)  # pretend the file holds old mock data
        conn.execute("PRAGMA user_version = 1")
        conn.close()  # Windows can't delete an open file
        storage.init_db(cfg, "k")
        self.assertNotIn("Lerato NGO", set(storage.load_records()["org"]))
        self.assertFalse(storage.get_org("Lerato NGO")["sample_loaded"])  # can load it again
        self.assertTrue(storage.get_org("Org A")["sample_loaded"])
        self.assertIsNotNone(storage.get_org("Lerato NGO"))  # the registration itself is kept


class TestDemoTools(AppTestCase):
    def test_reset_removes_typed_cases(self):
        self.open("views/1_Intake.py")
        fill_intake(self.at, "REG-TEMP")
        self.at.button[0].click().run()
        self.assertIn("Lerato NGO", set(storage.load_records()["org"]))
        self.sidebar_button("Reset demo data").click().run()
        self.assertFalse(self.at.exception, self.at.exception)
        self.assertNotIn("Lerato NGO", set(storage.load_records()["org"]))


if __name__ == "__main__":
    unittest.main()
