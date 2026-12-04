"""Home page. Opened through app.py's menu (run with: python -m streamlit run app.py)."""
import streamlit as st

from core import storage
from core.anonymise import THRESHOLD
from core.ui import APP_NAME, TAGLINE, setup

ctx = setup("Home")

st.title(APP_NAME)
st.markdown(f"#### {TAGLINE}")
st.markdown(
    """
**Capture once, report many times.** Social workers record standardised, anonymised case
details at the point of service. DSD and donor reports and a sector-wide dashboard are then
generated automatically, so nobody spends days counting paper registers at quarter end.

Use the pages in the sidebar:
1. **Intake**: record a new case. The client gets an anonymised **Client File Number (CFN)**.
2. **Reports**: generate a DSD or donor report for one organisation and download it.
3. **Sector Dashboard**: anonymised trends across all organisations, percentages only.
"""
)

st.subheader("How survivor data is protected")
st.markdown(
    f"""
- **No names, ID numbers, phone numbers or addresses** are captured. Only age groups,
  areas and categories.
- The organisation's register number is turned into a **Client File Number** with a keyed
  hash (HMAC-SHA256). The register number itself is never stored, and the CFN can't be
  reversed without the secret key.
- **Small-number suppression:** any count from 1 to {THRESHOLD - 1} is shown as "<{THRESHOLD}" in every
  table, chart and export, plus extra cells where needed so hidden numbers can't be worked
  out from totals.
- Sector figures are **percentages with clear denominators**, not raw case counts.
"""
)

records = ctx["records"]
c1, c2, c3 = st.columns(3)
c1.metric("Records in demo database", f"{len(records):,}")
c2.metric("Organisations", records["org"].nunique())
c3.metric("Reporting periods", records["quarter"].nunique())

if ctx["is_demo_key"]:
    st.caption("🔑 Running with the DEMO key for Client File Numbers. "
               "Set CFN_SECRET_KEY in .streamlit/secrets.toml for real use.")

with st.expander("Demo tools"):
    st.write("Delete all records and reload the original mock data.")
    if st.button("Reset demo data"):
        storage.reset_db()
        st.rerun()
