"""Intake: capture one case at the point of service. Fields come from config/intake_fields.toml."""
from datetime import date

import streamlit as st

from core import storage
from core.anonymise import make_cfn
from core.ui import setup

ctx = setup("Intake")
cfg = ctx["cfg"]

st.title("Intake")
st.write("Record a new case. Dropdowns only, so no identifying details end up in the data.")

with st.form("intake", clear_on_submit=True):
    org = st.selectbox("Organisation", cfg["orgs"])
    register_number = st.text_input(
        "Your organisation's register / file number",
        help="Used only to create the anonymised Client File Number. It is NOT stored.",
    )
    intake_date = st.date_input("Date of first contact", value=date.today(), max_value=date.today())

    values = {}
    cols = st.columns(2)
    for i, field in enumerate(cfg["fields"]):
        with cols[i % 2]:
            name, label = field["name"], field["label"]
            if field["type"] == "select":
                values[name] = st.selectbox(label, field["options"])
            elif field["type"] == "multiselect":
                values[name] = ";".join(st.multiselect(label, field["options"]))
            elif field["type"] == "number":
                values[name] = int(st.number_input(label, min_value=0, step=1, value=0))

    submitted = st.form_submit_button("Save case", type="primary")

if submitted:
    if not register_number.strip():
        st.error("Enter the register / file number so a Client File Number can be created.")
    else:
        cfn = make_cfn(org, register_number, ctx["key"])
        record = {"cfn": cfn, "org": org, "intake_date": intake_date.isoformat(), **values}
        storage.add_record(cfg, record)
        st.success(f"Case saved. Client File Number: **{cfn}**")
        st.caption("Write this CFN in the client's paper file. The same register number "
                   "always gives the same CFN, so it can be looked up again.")
