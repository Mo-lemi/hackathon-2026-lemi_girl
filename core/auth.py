"""Demo organisation sign-in.

Each organisation has one shared password, kept in .streamlit/secrets.toml (gitignored):

    [org_passwords]
    "Org A" = "..."

If that block is missing, every organisation uses DEMO_PASSWORD and the sign-in page says so.
The signed-in organisation lives in st.session_state (this browser tab only), so Intake and
Reports only ever see that organisation's data.

This is a DEMO login: no user accounts, no lock-out, no password resets. A real deployment
would use proper sign-in (e.g. Streamlit's st.login with an identity provider).
"""
import hmac

import streamlit as st

DEMO_PASSWORD = "demo"
SESSION_KEY = "org"


def get_passwords(orgs):
    """Return ({org: password}, is_demo). Reads [org_passwords] from Streamlit secrets."""
    try:
        configured = st.secrets.get("org_passwords")
    except Exception:  # no secrets file
        configured = None
    if configured:
        return {org: str(pw) for org, pw in dict(configured).items()}, False
    return {org: DEMO_PASSWORD for org in orgs}, True


def check_password(org, password, passwords):
    """True if `password` is right for `org`. compare_digest takes the same time whether the
    guess is nearly right or completely wrong, so timing can't leak the password."""
    expected = passwords.get(org)
    if not expected or not password:
        return False
    return hmac.compare_digest(password.encode(), expected.encode())


def signed_in_org():
    return st.session_state.get(SESSION_KEY)


def sign_in(org):
    st.session_state[SESSION_KEY] = org


def sign_out():
    # Forget everything from this session (signed-in org, last CFN shown, form state).
    st.session_state.clear()
