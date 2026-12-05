"""App tests: open the real app (app.py) headless with Streamlit's AppTest and click through it.

- The database is pointed at a temporary file, so tests never touch the demo data in data/.
- The tests set their own secrets (key + org passwords), so they don't depend on your
  .streamlit/secrets.toml.
"""
import tempfile
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

from core import storage

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["views/1_Intake.py", "views/2_Reports.py", "views/3_Sector_Dashboard.py"]
PASSWORDS = {"Org A": "pw-a", "Org B": "pw-b", "Org C": "pw-c", "Org D": "pw-d"}
SECRETS = {"CFN_SECRET_KEY": "test-key", "org_passwords": PASSWORDS}


def fill_intake(at, register="MY-REGISTER-777"):
    """Pick the first option in every dropdown on the Intake form and type a register number."""
    at.text_input[0].input(register)
    for box in at.main.selectbox:
        box.select(box.options[0])


class AppTestCase(unittest.TestCase):
    sign_in_as = "Org A"  # None = stay signed out
    secrets = SECRETS

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.real_db = storage.DB_PATH
        storage.DB_PATH = Path(self.tmp.name) / "test.db"
        self.at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)
        self.at.secrets.update(self.secrets)
        self.at.run()
        self.assertFalse(self.at.exception, self.at.exception)
        if self.sign_in_as:
            self.sign_in(self.sign_in_as)

    def tearDown(self):
        storage.DB_PATH = self.real_db
        self.tmp.cleanup()

    def sign_in(self, org, password=None):
        self.at.selectbox[0].select(org)
        self.at.text_input[0].input(password if password is not None else PASSWORDS[org])
        self.at.button[0].click().run()
        self.assertFalse(self.at.exception, self.at.exception)

    def sign_out(self):
        self.at.sidebar.button[0].click().run()  # "Sign out" is the first sidebar button

    def open(self, page):
        self.at.switch_page(page).run()
        self.assertFalse(self.at.exception, (page, self.at.exception))


class TestSignIn(AppTestCase):
    sign_in_as = None

    def test_app_opens_on_sign_in_with_no_menu(self):
        self.assertEqual(self.at.main.subheader[0].value, "Sign in")
        self.assertEqual(len(self.at.sidebar.expander), 0)

    def test_wrong_password_is_refused(self):
        self.sign_in("Org A", "wrong")
        self.assertEqual(len(self.at.error), 1)
        self.assertEqual(self.at.main.subheader[0].value, "Sign in")

    def test_another_orgs_password_is_refused(self):
        self.sign_in("Org A", PASSWORDS["Org B"])
        self.assertEqual(len(self.at.error), 1)

    def test_right_password_opens_home_for_that_org(self):
        self.sign_in("Org B")
        self.assertEqual(self.at.title[0].value, "Khepcha")
        self.assertIn("Org B", self.at.sidebar.caption[0].value)

    def test_other_pages_cannot_be_opened_before_sign_in(self):
        for page in PAGES:
            with self.subTest(page):
                with self.assertRaises(Exception):  # the page isn't registered, so it can't run
                    self.at.switch_page(page).run()

    def test_no_demo_password_hint_when_passwords_are_set(self):
        self.assertFalse(any("Demo:" in c.value for c in self.at.main.caption))


class TestDemoPassword(AppTestCase):
    sign_in_as = None
    secrets = {"CFN_SECRET_KEY": "test-key"}  # no [org_passwords] block

    def test_demo_password_works_and_is_announced(self):
        self.assertTrue(any('"demo"' in c.value for c in self.at.main.caption))
        self.sign_in("Org C", "demo")
        self.assertEqual(self.at.title[0].value, "Khepcha")


class TestSignOut(AppTestCase):
    def test_sign_out_returns_to_sign_in(self):
        self.sign_out()
        self.assertEqual(self.at.main.subheader[0].value, "Sign in")
        self.assertEqual(len(self.at.sidebar.expander), 0)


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

    def test_home_counts_only_the_signed_in_orgs_records(self):
        mine = (storage.load_records()["org"] == "Org A").sum()
        self.assertEqual(self.at.metric[0].value, f"{mine:,}")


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
        self.assertEqual(records.iloc[-1]["org"], "Org A")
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


class TestReports(AppTestCase):
    def test_no_organisation_box_and_nothing_built_until_both_are_chosen(self):
        self.open("views/2_Reports.py")
        self.assertEqual([box.label for box in self.at.selectbox], ["Report", "Reporting period"])
        self.assertEqual([box.value for box in self.at.selectbox], [None, None])
        self.assertEqual(len(self.at.dataframe), 0)
        self.assertIn("Choose a report", self.at.main.caption[-1].value)
        self.at.selectbox[0].select(self.at.selectbox[0].options[0]).run()  # one is not enough
        self.assertEqual(len(self.at.dataframe), 0)

    def test_latest_quarter_is_listed_first_and_all_periods_last(self):
        self.open("views/2_Reports.py")
        options = self.at.selectbox[1].options
        self.assertEqual(options[-1], "All periods")
        self.assertEqual(options[:-1], sorted(options[:-1], reverse=True))

    def test_report_uses_only_the_signed_in_orgs_records(self):
        for org in PASSWORDS:
            with self.subTest(org):
                self.sign_out()
                self.sign_in(org)
                self.open("views/2_Reports.py")
                self.at.selectbox[0].select(self.at.selectbox[0].options[0])
                self.at.selectbox[1].select("All periods").run()
                self.assertFalse(self.at.exception, self.at.exception)
                mine = (storage.load_records()["org"] == org).sum()
                line = self.at.main.caption[0].value
                self.assertIn(f"captured by **{org}**", line)
                self.assertIn(f"Built from **{mine:,}** intake records", line)

    def test_every_template_renders(self):
        self.open("views/2_Reports.py")
        self.at.selectbox[1].select(self.at.selectbox[1].options[0])
        for template in self.at.selectbox[0].options:
            with self.subTest(template):
                self.at.selectbox[0].select(template).run()
                self.assertFalse(self.at.exception, self.at.exception)
                self.assertGreater(len(self.at.dataframe), 0)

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


class TestStorage(AppTestCase):
    def test_database_is_rebuilt_when_the_org_list_changes(self):
        from core.reports import load_intake_config
        cfg = load_intake_config()
        storage.reset_db()
        storage.init_db(dict(cfg, orgs=["Old org"]), "k")
        self.assertEqual(set(storage.load_records()["org"]), {"Old org"})
        storage.init_db(cfg, "k")  # new org names in the config -> fresh mock data
        self.assertEqual(set(storage.load_records()["org"]), set(cfg["orgs"]))


class TestDemoTools(AppTestCase):
    def test_reset_brings_back_the_mock_data(self):
        self.open("views/1_Intake.py")
        fill_intake(self.at, "REG-TEMP")
        self.at.button[0].click().run()
        added = len(storage.load_records())
        reset = next(b for b in self.at.sidebar.button if b.label == "Reset demo data")
        reset.click().run()
        self.assertFalse(self.at.exception, self.at.exception)
        self.assertEqual(len(storage.load_records()), added - 1)


if __name__ == "__main__":
    unittest.main()
