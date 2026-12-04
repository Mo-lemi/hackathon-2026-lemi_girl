"""Entry point, sidebar menu and sidebar extras. Run with: python -m streamlit run app.py

st.navigation lets us name each page in the sidebar (so the first item says "Home",
not the file name "app"). Anything put in st.sidebar here shows on EVERY page, under the
page links, so the safety notes and demo tools live here once instead of on each page.
"""
import streamlit as st

from core import storage
from core.anonymise import THRESHOLD

pages = [
    st.Page("home.py", title="Home", icon=":material/home:", default=True),
    st.Page("pages/1_Intake.py", title="Intake", icon=":material/edit_note:", url_path="intake"),
    st.Page("pages/2_Reports.py", title="Reports", icon=":material/description:",
            url_path="reports"),
    st.Page("pages/3_Sector_Dashboard.py", title="Sector Dashboard",
            icon=":material/insights:", url_path="sector-dashboard"),
]
page = st.navigation(pages)

with st.sidebar:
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
