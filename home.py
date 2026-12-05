"""Home page. Opened through app.py's menu (run with: python -m streamlit run app.py).

Kept short on purpose: one-line pitch, a card per page and the key numbers. The full safety
details and demo tools are in the sidebar (see app.py).
"""
import streamlit as st

from core.anonymise import THRESHOLD
from core.ui import APP_NAME, TAGLINE, setup

ctx = setup("Home")
all_records = ctx["records"]
records = all_records[all_records["org"] == ctx["org"]]  # this organisation's own records

st.title(APP_NAME)
st.markdown(f"**{TAGLINE}** Capture a case once; DSD and donor reports build themselves.")

# One card per page: (page file, icon, title, one line of text).
cards = [
    ("views/1_Intake.py", ":material/edit_note:", "Intake", "Record a case. The client gets an anonymised file number."),
    ("views/4_Find_a_case.py", ":material/search:", "Find a case", "Look up a client by register number or CFN."),
    ("views/2_Reports.py", ":material/description:", "Reports", "A DSD or donor report in one click, ready to download."),
    ("views/3_Sector_Dashboard.py", ":material/insights:", "Sector Dashboard", "Sector-wide trends, percentages only."),
]
for col, (page, icon, title, text) in zip(st.columns(len(cards)), cards):
    with col.container(border=True):
        st.markdown(f"##### {icon} {title}")
        st.caption(text)
        st.page_link(page, label="Open", icon=":material/arrow_forward:")

c1, c2, c3 = st.columns(3)
c1.metric("Your records", f"{len(records):,}")
c2.metric("Quarters", records["quarter"].nunique())
c3.metric("Latest case", records["intake_date"].max() if len(records) else "None yet")

if records.empty:
    st.info("No cases yet. Record your first case on **Intake**, or use **Demo tools → "
            "Load sample history** in the sidebar to see what reports look like.",
            icon=":material/lightbulb:")

st.caption(f"🛡️ No names or IDs · Keyed-hash file numbers · Counts under {THRESHOLD} hidden")

if ctx["is_demo_key"]:
    st.caption("🔑 Running with the DEMO key for Client File Numbers. "
               "Set CFN_SECRET_KEY in .streamlit/secrets.toml for real use.")
