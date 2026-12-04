"""Home page. Opened through app.py's menu (run with: python -m streamlit run app.py).

Kept short on purpose: one-line pitch, a card per page, the key numbers, and the safety
details folded away in an expander for anyone who wants them.
"""
import streamlit as st

from core import storage
from core.anonymise import THRESHOLD
from core.ui import APP_NAME, TAGLINE, setup

ctx = setup("Home")
records = ctx["records"]

st.title(APP_NAME)
st.markdown(f"**{TAGLINE}** Capture a case once; DSD and donor reports build themselves.")

# One card per page: (page file, icon, title, one line of text).
cards = [
    ("pages/1_Intake.py", ":material/edit_note:", "Intake", "Record a case. The client gets an anonymised file number."),
    ("pages/2_Reports.py", ":material/description:", "Reports", "A DSD or donor report in one click, ready to download."),
    ("pages/3_Sector_Dashboard.py", ":material/insights:", "Sector Dashboard", "Trends across all organisations, percentages only."),
]
for col, (page, icon, title, text) in zip(st.columns(3), cards):
    with col.container(border=True):
        st.markdown(f"##### {icon} {title}")
        st.caption(text)
        st.page_link(page, label="Open", icon=":material/arrow_forward:")

c1, c2, c3 = st.columns(3)
c1.metric("Records", f"{len(records):,}")
c2.metric("Organisations", records["org"].nunique())
c3.metric("Quarters", records["quarter"].nunique())

st.caption(f"🛡️ No names or IDs · Keyed-hash file numbers · Counts under {THRESHOLD} hidden")

with st.expander("How survivor data is protected"):
    st.markdown(
        f"""
- **No names, ID numbers, phone numbers or addresses** are captured. Only age groups,
  areas and categories.
- The organisation's register number is turned into a **Client File Number (CFN)** with a
  keyed hash (HMAC-SHA256). The register number is never stored, and the CFN can't be
  reversed without the secret key.
- **Small-number suppression:** any count from 1 to {THRESHOLD - 1} is shown as "<{THRESHOLD}" in
  every table, chart and export, plus extra cells where needed so hidden numbers can't be
  worked out from totals.
- Sector figures are **percentages with clear denominators**, not raw case counts.
"""
    )

if ctx["is_demo_key"]:
    st.caption("🔑 Running with the DEMO key for Client File Numbers. "
               "Set CFN_SECRET_KEY in .streamlit/secrets.toml for real use.")

with st.expander("Demo tools"):
    st.write("Delete all records and reload the original mock data.")
    if st.button("Reset demo data"):
        storage.reset_db()
        st.rerun()
