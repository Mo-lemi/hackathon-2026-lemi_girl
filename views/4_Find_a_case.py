"""Find a case: look up a client's intake record(s) by register number or CFN.
Only the signed-in organisation's cases; exact match only (see core/cases.py)."""
import streamlit as st

from core.cases import case_table, find_cases, to_cfn
from core.ui import setup

ctx = setup("Find a case")
org = ctx["org"]

st.title("Find a case")
st.write("Look up a client you recorded, using the number from your register or their CFN.")

# clear_on_submit: the number is gone from the box after searching (shared screens), and
# nothing is kept once you leave this page.
with st.form("find_case", clear_on_submit=True):
    query = st.text_input(
        "Register number or CFN",
        placeholder="e.g. 2026-0142 or CFN-7Q2K9X",
        help="Exact match only, and only your organisation's cases. The register number is "
             "turned into the CFN the same way Intake does it, and is not stored.",
    )
    searched = st.form_submit_button("Find", type="primary", icon=":material/search:")

if not searched:
    st.caption("Only your organisation's cases can be found. Exact match only: there is no "
               "list of clients to browse.")
    st.stop()

cfn = to_cfn(query, org, ctx["key"])
if cfn is None:
    st.error("Type a register number or CFN first.")
    st.stop()

found = find_cases(ctx["records"], org, query, ctx["key"])
if found.empty:
    st.warning(f"No case found for that number at **{org}**. Check the number, or record the "
               "case on **Intake**.")
    st.stop()

times = "1 intake" if len(found) == 1 else f"{len(found)} intakes"
st.success(f"**{cfn}** · {times} recorded by **{org}**")
st.table(case_table(found, ctx["cfg"]))
