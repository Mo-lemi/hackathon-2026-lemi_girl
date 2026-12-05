"""Tests for core/auth.py: password checks (no Streamlit needed)."""
import unittest

from core.auth import check_password

PASSWORDS = {"Org A": "pw-a", "Org B": "pw-b"}


class TestCheckPassword(unittest.TestCase):
    def test_right_password(self):
        self.assertTrue(check_password("Org A", "pw-a", PASSWORDS))

    def test_wrong_password(self):
        self.assertFalse(check_password("Org A", "pw-b", PASSWORDS))

    def test_empty_password(self):
        self.assertFalse(check_password("Org A", "", PASSWORDS))

    def test_unknown_org(self):
        self.assertFalse(check_password("Org Z", "pw-a", PASSWORDS))

    def test_org_with_no_password_set_cannot_sign_in(self):
        self.assertFalse(check_password("Org A", "", {"Org A": ""}))


if __name__ == "__main__":
    unittest.main()
