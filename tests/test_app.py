"""App tests: open the real app (app.py) headless with Streamlit's AppTest and click through it.

The database is pointed at a temporary file, so tests never touch the demo data in data/.
"""
import os
import tempfile
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

from core import storage

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["pages/1_Intake.py", "pages/2_Reports.py", "pages/3_Sector_Dashboard.py"]


class AppTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.real_db = storage.DB_PATH
        storage.DB_PATH = Path(self.tmp.name) / "test.db"
        self.at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
        self.assertFalse(self.at.exception, self.at.exception)

    def tearDown(self):
        storage.DB_PATH = self.real_db
        self.tmp.cleanup()

    def open(self, page):
        self.at.switch_page(page).run()
        self.assertFalse(self.at.exception, (page, self.at.exception))


class TestNavigation(AppTestCase):
    def test_app_opens_on_home(self):
        self.assertEqual(self.at.title[0].value, "Khepcha")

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


def fill_intake(at, register="MY-REGISTER-777"):
    """Pick the first option in every dropdown on the Intake form and type a register number."""
    at.text_input[0].input(register)
    for box in at.main.selectbox:
        box.select(box.options[0])


class TestIntake(AppTestCase):
    def test_dropdowns_start_empty(self):
        self.open("pages/1_Intake.py")
        self.assertTrue(all(box.value is None for box in self.at.main.selectbox))

    def test_saving_a_case_gives_a_cfn_and_never_stores_the_register_number(self):
        self.open("pages/1_Intake.py")
        before = len(storage.load_records())
        fill_intake(self.at)
        self.at.button[0].click().run()  # the form's "Save case" button
        self.assertFalse(self.at.exception, self.at.exception)

        self.assertIn("CFN-", self.at.success[0].value)
        records = storage.load_records()
        self.assertEqual(len(records), before + 1)
        everything = records.astype(str).to_string()
        self.assertNotIn("MY-REGISTER-777", everything.upper())

    def test_form_is_empty_again_after_a_successful_save(self):
        self.open("pages/1_Intake.py")
        fill_intake(self.at)
        self.at.button[0].click().run()
        self.assertTrue(all(box.value is None for box in self.at.main.selectbox))
        self.assertEqual(self.at.text_input[0].value, "")

    def test_empty_register_number_shows_an_error_and_saves_nothing(self):
        self.open("pages/1_Intake.py")
        before = len(storage.load_records())
        self.at.button[0].click().run()
        self.assertEqual(len(self.at.error), 1)
        self.assertEqual(len(storage.load_records()), before)

    def test_unanswered_dropdown_is_named_saves_nothing_and_keeps_the_answers(self):
        self.open("pages/1_Intake.py")
        before = len(storage.load_records())
        fill_intake(self.at)
        first_label = self.at.main.selectbox[1].label
        self.at.main.selectbox[1].set_value(None)  # leave one question unanswered
        self.at.button[0].click().run()
        self.assertEqual(len(self.at.error), 1)
        self.assertIn(first_label, self.at.error[0].value)
        self.assertEqual(len(storage.load_records()), before)
        self.assertIsNotNone(self.at.main.selectbox[0].value)  # the organisation is still picked


class TestSectorDashboard(AppTestCase):
    def test_waits_for_a_period_then_shows_charts(self):
        self.open("pages/3_Sector_Dashboard.py")
        self.assertIsNone(self.at.selectbox[0].value)
        self.assertIn("Choose a period", self.at.main.caption[-1].value)
        self.at.selectbox[0].select("All periods").run()
        self.assertFalse(self.at.exception, self.at.exception)
        self.assertGreater(len(self.at.metric), 0)


class TestReports(AppTestCase):
    def test_boxes_start_empty_and_nothing_is_built_until_all_three_are_chosen(self):
        self.open("pages/2_Reports.py")
        self.assertEqual([box.value for box in self.at.selectbox], [None, None, None])
        self.assertEqual(len(self.at.dataframe), 0)
        self.assertIn("Choose an organisation", self.at.main.caption[-1].value)
        self.at.selectbox[0].select("Org A").run()  # one of three is not enough
        self.assertEqual(len(self.at.dataframe), 0)

    def test_latest_quarter_is_listed_first_and_all_periods_last(self):
        self.open("pages/2_Reports.py")
        options = self.at.selectbox[2].options
        self.assertEqual(options[-1], "All periods")
        self.assertEqual(options[:-1], sorted(options[:-1], reverse=True))

    def test_every_org_and_template_renders(self):
        self.open("pages/2_Reports.py")
        orgs = self.at.selectbox[0].options
        templates = self.at.selectbox[1].options
        self.at.selectbox[2].select(self.at.selectbox[2].options[0])
        for org in orgs:
            for template in templates:
                with self.subTest(org=org, template=template):
                    self.at.selectbox[0].select(org)
                    self.at.selectbox[1].select(template)
                    self.at.run()
                    self.assertFalse(self.at.exception, self.at.exception)
                    self.assertGreater(len(self.at.dataframe), 0)
                    self.assertIn(f"captured by **{org}**", self.at.main.caption[0].value)

    def test_no_developer_text_on_the_page(self):
        self.open("pages/2_Reports.py")
        page_text = " ".join(m.value for m in self.at.markdown)
        self.assertNotIn("report_templates.toml", page_text)
        self.assertNotIn("(demo)", " ".join(self.at.selectbox[0].options))
        self.assertNotIn("placeholder", " ".join(self.at.selectbox[1].options).lower())


class TestStorage(AppTestCase):
    def test_database_is_rebuilt_when_the_org_list_changes(self):
        from core.reports import load_intake_config
        cfg = load_intake_config()
        old = dict(cfg, orgs=["Old org"])
        storage.reset_db()
        storage.init_db(old, "k")
        self.assertEqual(set(storage.load_records()["org"]), {"Old org"})
        storage.init_db(cfg, "k")  # new org names in the config -> fresh mock data
        self.assertEqual(set(storage.load_records()["org"]), set(cfg["orgs"]))


class TestDemoTools(AppTestCase):
    def test_reset_brings_back_the_mock_data(self):
        self.open("pages/1_Intake.py")
        fill_intake(self.at, "REG-TEMP")
        self.at.button[0].click().run()
        added = len(storage.load_records())
        self.at.sidebar.button[0].click().run()  # "Reset demo data"
        self.assertFalse(self.at.exception, self.at.exception)
        self.assertEqual(len(storage.load_records()), added - 1)


if __name__ == "__main__":
    unittest.main()
