"""Intake: capture one case at the point of service. Fields come from config/intake_fields.toml."""
from datetime import date, timedelta

import streamlit as st

from core import storage
from core.anonymise import make_cfn
from core.ui import setup

ctx = setup("Intake")
cfg = ctx["cfg"]

st.title("Intake")
st.write("Record a new case. Dropdowns only, so no identifying details end up in the data.")

# After a successful save the page reloads with a brand-new (empty) form, and the CFN is shown
# here. If saving fails, the form keeps what was picked, so nothing has to be chosen again.
saved_cfn = st.session_state.pop("saved_cfn", None)
if saved_cfn:
    st.success(f"Case saved. Client File Number: **{saved_cfn}**")
    st.caption("Write this CFN in the client's paper file. The same register number "
               "always gives the same CFN, so it can be looked up again.")

form_number = st.session_state.setdefault("intake_form_number", 0)
# enter_to_submit=False: pressing Enter in a box must NOT save a half-filled form. Tab moves on.
with st.form(f"intake_{form_number}", enter_to_submit=False):
    register_number = st.text_input(
        "Client's file number (from your register)",
        placeholder="e.g. 2026-0142",
        help="The number your organisation already gives this client in its paper register or "
             "client file. It is turned into an anonymised Client File Number and is NOT stored.",
    )
    # At most a year back: an old date by mistake would add an empty quarter to every trend.
    intake_date = st.date_input("Date of first contact", value=date.today(),
                                min_value=date.today() - timedelta(days=365),
                                max_value=date.today())

    # Dropdowns start empty, so a rushed save can't record default answers nobody chose.
    values = {}
    cols = st.columns(2)
    for i, field in enumerate(cfg["fields"]):
        with cols[i % 2]:
            name, label = field["name"], field["label"]
            if field["type"] == "select":
                values[name] = st.selectbox(label, field["options"], index=None,
                                            placeholder="Choose an option")
            elif field["type"] == "multiselect":
                values[name] = ";".join(st.multiselect(label, field["options"]))
            elif field["type"] == "number":
                values[name] = int(st.number_input(label, min_value=0, step=1, value=0))

    submitted = st.form_submit_button("Save case", type="primary")

if submitted:
    labels = {f["name"]: f["label"] for f in cfg["fields"]}
    required = {f["name"] for f in cfg["fields"] if f.get("required")}
    # Empty dropdown, or a required tick-box list (e.g. forms of abuse) with nothing ticked.
    missing = [labels[n] for n, v in values.items() if v is None or (n in required and v == "")]
    if not register_number.strip():
        st.error("Enter the register / file number so a Client File Number can be created.")
    elif missing:
        st.error("Please choose: " + ", ".join(missing) + ". Nothing was saved.")
    else:
        org = ctx["org"]  # always the signed-in organisation
        cfn = make_cfn(org, register_number, ctx["key"])
        record = {"cfn": cfn, "org": org, "intake_date": intake_date.isoformat(), **values}
        try:
            storage.add_record(cfg, record)
        except Exception:
            # e.g. the database is locked or full. No technical details on screen (they could
            # show data); the form keeps the answers, so nothing has to be picked again.
            st.error("The case could not be saved. Nothing was saved, and your answers are "
                     "still in the form: please press Save case again. If it keeps failing, "
                     "write the case on paper and capture it later.")
        else:
            st.session_state["saved_cfn"] = cfn
            st.session_state["intake_form_number"] += 1  # a new form key = a fresh, empty form
            st.rerun()
