"""Entry point, sign-in gate, sidebar menu and sidebar extras.
Run with: python -m streamlit run app.py

Page files live in views/ (not pages/): a folder called pages/ switches Streamlit into its
old automatic-menu mode, which clashes with st.navigation.

Until an organisation signs in, the ONLY page that exists is "Sign in" (so no other page can
be opened, even by typing its address). After sign-in, st.navigation lists the real pages.
Anything put in st.sidebar here shows on EVERY page, under the page links.
"""
import streamlit as st

from core import auth, storage
from core.anonymise import THRESHOLD

if auth.signed_in_org() is None:
    sign_in = st.Page("views/0_Sign_in.py", title="Sign in", icon=":material/login:")
    st.navigation([sign_in], position="hidden").run()
    st.stop()

pages = [
    st.Page("home.py", title="Home", icon=":material/home:", default=True),
    st.Page("views/1_Intake.py", title="Intake", icon=":material/edit_note:", url_path="intake"),
    st.Page("views/2_Reports.py", title="Reports", icon=":material/description:",
            url_path="reports"),
    st.Page("views/3_Sector_Dashboard.py", title="Sector Dashboard",
            icon=":material/insights:", url_path="sector-dashboard"),
]
page = st.navigation(pages)

with st.sidebar:
    st.caption(f"Signed in as **{auth.signed_in_org()}**")
    if st.button("Sign out", icon=":material/logout:"):
        auth.sign_out()
        st.rerun()
    with st.expander("How survivor data is protected"):
        st.markdown(
            f"""
- **No names, ID numbers, phone numbers or addresses** are captured. Only age groups,
  areas and categories.
- The organisation's register number becomes a **Client File Number (CFN)** through a
  keyed hash (HMAC-SHA256). The register number is never stored, and the CFN can't be
  reversed without the secret key.
- **Small-number suppression:** counts from 1 to {THRESHOLD - 1} show as "<{THRESHOLD}" in every
  table, chart and export, plus extra cells where needed so hidden numbers can't be
  worked out from totals.
- Sector figures are **percentages with clear denominators**, not raw case counts.
"""
        )
    with st.expander("Demo tools"):
        st.caption("Delete all records and reload the original mock data.")
        if st.button("Reset demo data"):
            storage.reset_db()
            st.rerun()

page.run()
