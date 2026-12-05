"""Organisation registration and sign-in.

- An organisation registers with a name and a password. Only a salted hash of the password is
  stored (PBKDF2-SHA256 from Python's standard library), never the password itself.
- Sign-in is by typing the organisation name + password. The public page never lists which
  organisations use Khepcha (that would reveal which NGOs and shelters are on the platform).
- The signed-in organisation lives in st.session_state (this browser tab only), so Intake and
  Reports only ever see that organisation's data.

This is a DEMO login: anyone can register, there are no staff accounts, lock-out or resets.
In production, new organisations would be approved by a network administrator first.
"""
import hashlib
import hmac
import os

import streamlit as st

from core import storage

ITERATIONS = 200_000  # slow on purpose, so stolen hashes are expensive to guess
MIN_PASSWORD = 8
SESSION_KEY = "org"


def hash_password(password, salt_hex=None):
    """Return (salt, hash) as hex text. A new random salt unless one is given."""
    salt_hex = salt_hex or os.urandom(16).hex()
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), ITERATIONS)
    return salt_hex, digest.hex()


def clean_name(name):
    """Trim and collapse spaces: "  Lerato   NGO " -> "Lerato NGO"."""
    return " ".join((name or "").split())


def registration_error(name, password, confirm, network_orgs):
    """Why this registration can't go ahead, or None if it can."""
    if len(name) < 2:
        return "Enter your organisation's name."
    if name.lower() in {o.lower() for o in network_orgs}:  # sample orgs are reserved
        return "That organisation name is already registered."
    if len(password) < MIN_PASSWORD:
        return f"Use a password of at least {MIN_PASSWORD} characters."
    if password != confirm:
        return "The two passwords don't match."
    return None


def register(name, password, confirm, network_orgs):
    """Register a new organisation. Returns (registered name, None) or (None, error message)."""
    name = clean_name(name)
    error = registration_error(name, password, confirm, network_orgs)
    if error:
        return None, error
    salt, password_hash = hash_password(password)
    if not storage.add_org(name, salt, password_hash):
        return None, "That organisation name is already registered."
    return name, None


def verify(name, password):
    """The organisation's registered name if the password is right, else None."""
    org = storage.get_org(clean_name(name))
    if org is None or not password:
        hash_password(password or "x")  # same work either way, so timing doesn't reveal names
        return None
    _, attempt = hash_password(password, org["salt"])
    # compare_digest takes the same time however close the guess is.
    return org["name"] if hmac.compare_digest(attempt, org["password_hash"]) else None


def ensure_sample_orgs(intake_cfg):
    """Make sure each sample organisation can sign in with the demo password.
    Cheap after the first time: it only hashes a password for an org that is missing."""
    for org in intake_cfg["network_orgs"]:
        if storage.get_org(org) is None:
            salt, password_hash = hash_password(intake_cfg["demo_password"])
            storage.add_org(org, salt, password_hash, sample_loaded=True)  # already has mock data


def signed_in_org():
    return st.session_state.get(SESSION_KEY)


def sign_in(org):
    st.session_state[SESSION_KEY] = org


def sign_out():
    # Forget everything from this session (signed-in org, last CFN shown, form state).
    st.session_state.clear()
