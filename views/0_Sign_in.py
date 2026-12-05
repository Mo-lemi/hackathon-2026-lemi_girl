"""Sign in / register: the only page shown until an organisation has signed in (see app.py)."""
import streamlit as st

from core import auth
from core.ui import APP_NAME, TAGLINE, setup

ctx = setup("Sign in", home_link=False)

_, middle, _ = st.columns([1, 2, 1])  # centre the box on the page
with middle:
    st.title(APP_NAME)
    st.markdown(f"**{TAGLINE}** Capture a case once; DSD and donor reports build themselves.")

    sign_in_tab, register_tab = st.tabs(["Sign in", "Register a new organisation"])

    with sign_in_tab:
        with st.form("sign_in"):
            name = st.text_input("Organisation name")
            password = st.text_input("Password", type="password")
            if st.form_submit_button("Sign in", type="primary"):
                org = auth.verify(name, password)
                if org:
                    auth.sign_in(org)
                    st.rerun()
                st.error("That organisation name and password don't match.")

    with register_tab:
        with st.form("register"):
            new_name = st.text_input("Organisation name", placeholder="e.g. Lerato Women's Centre")
            new_password = st.text_input("Choose a password", type="password",
                                         help=f"At least {auth.MIN_PASSWORD} characters.")
            confirm = st.text_input("Type the password again", type="password")
            if st.form_submit_button("Register and sign in", type="primary"):
                org, error = auth.register(new_name, new_password, confirm,
                                           ctx["cfg"]["network_orgs"])
                if org:
                    auth.sign_in(org)
                    st.rerun()
                st.error(error)
