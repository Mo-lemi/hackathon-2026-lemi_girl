"""Sign in: the only page shown until an organisation has signed in (see app.py)."""
import streamlit as st

from core import auth
from core.ui import APP_NAME, TAGLINE, setup

ctx = setup("Sign in", home_link=False)
orgs = ctx["cfg"]["orgs"]
passwords, is_demo = auth.get_passwords(orgs)

st.title(APP_NAME)
st.markdown(f"**{TAGLINE}** Capture a case once; DSD and donor reports build themselves.")

left, _ = st.columns([1, 1])
with left:
    with st.form("sign_in"):
        st.subheader("Sign in")
        org = st.selectbox("Organisation", orgs, index=None, placeholder="Choose your organisation")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Sign in", type="primary")

    if submitted:
        if org and auth.check_password(org, password, passwords):
            auth.sign_in(org)
            st.rerun()
        else:
            st.error("That organisation and password don't match.")

    if is_demo:
        st.caption(f"Demo: the password is \"{auth.DEMO_PASSWORD}\" for every organisation.")
