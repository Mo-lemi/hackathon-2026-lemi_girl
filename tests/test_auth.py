"""Tests for core/auth.py: registration rules, password hashing and sign-in checks."""
import tempfile
import unittest
from pathlib import Path

from core import auth, storage

NETWORK = ["Org A"]


class DbCase(unittest.TestCase):
    """Each test gets its own empty database file."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.real_db = storage.DB_PATH
        storage.DB_PATH = Path(self.tmp.name) / "test.db"

    def tearDown(self):
        storage.DB_PATH = self.real_db
        self.tmp.cleanup()


class TestHashing(unittest.TestCase):
    def test_same_password_and_salt_give_the_same_hash(self):
        salt, first = auth.hash_password("correct horse")
        self.assertEqual(auth.hash_password("correct horse", salt)[1], first)

    def test_new_salt_every_time(self):
        self.assertNotEqual(auth.hash_password("pw123456")[0], auth.hash_password("pw123456")[0])

    def test_hash_does_not_contain_the_password(self):
        self.assertNotIn("pw123456", "".join(auth.hash_password("pw123456")))


class TestRegister(DbCase):
    def test_register_then_sign_in(self):
        name, error = auth.register("  Lerato   NGO ", "password1", "password1", NETWORK)
        self.assertEqual((name, error), ("Lerato NGO", None))
        self.assertEqual(auth.verify("Lerato NGO", "password1"), "Lerato NGO")

    def test_name_is_not_case_sensitive_at_sign_in(self):
        auth.register("Lerato NGO", "password1", "password1", NETWORK)
        self.assertEqual(auth.verify("lerato ngo", "password1"), "Lerato NGO")

    def test_wrong_password_unknown_name_and_empty_password_fail(self):
        auth.register("Lerato NGO", "password1", "password1", NETWORK)
        self.assertIsNone(auth.verify("Lerato NGO", "password2"))
        self.assertIsNone(auth.verify("Nobody", "password1"))
        self.assertIsNone(auth.verify("Lerato NGO", ""))

    def test_duplicate_name_is_refused_in_any_letter_case(self):
        auth.register("Lerato NGO", "password1", "password1", NETWORK)
        name, error = auth.register("LERATO ngo", "password2", "password2", NETWORK)
        self.assertIsNone(name)
        self.assertIn("already registered", error)

    def test_network_sample_names_cannot_be_registered(self):
        self.assertIsNone(auth.register("org a", "password1", "password1", NETWORK)[0])

    def test_short_or_mismatched_passwords_and_empty_names_are_refused(self):
        self.assertIn("at least", auth.register("A NGO", "short", "short", NETWORK)[1])
        self.assertIn("don't match", auth.register("A NGO", "password1", "password2", NETWORK)[1])
        self.assertIn("name", auth.register(" ", "password1", "password1", NETWORK)[1])

    def test_password_is_never_stored(self):
        auth.register("Lerato NGO", "my-secret-pw", "my-secret-pw", NETWORK)
        self.assertNotIn("my-secret-pw", Path(storage.DB_PATH).read_bytes().decode("latin-1"))


class TestSampleHistory(DbCase):
    def test_loads_once_for_that_org_only(self):
        from core.reports import load_intake_config
        cfg = load_intake_config()
        storage.init_db(cfg, "k")
        auth.register("Lerato NGO", "password1", "password1", cfg["network_orgs"])
        before = storage.load_records()
        self.assertTrue(storage.add_sample_history(cfg, "k", "Lerato NGO"))
        self.assertFalse(storage.add_sample_history(cfg, "k", "Lerato NGO"))  # only once
        after = storage.load_records()
        new = after.iloc[len(before):]
        self.assertEqual(len(new), 150)
        self.assertEqual(set(new["org"]), {"Lerato NGO"})


if __name__ == "__main__":
    unittest.main()
