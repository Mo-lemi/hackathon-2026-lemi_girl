"""Reports: one organisation's DSD / donor report for a period, built from a config template."""
import re

import streamlit as st

from core.anonymise import THRESHOLD
from core.reports import build_report, report_to_csv
from core.ui import period_filter, setup

ctx = setup("Reports")
templates = ctx["templates"]

st.title("Reports")
st.write("Generate a compliance report for one organisation. Fields come from "
         "`config/report_templates.toml`.")

# The sector template is for the dashboard, not for one organisation's report.
report_ids = [t for t in templates if t != "sector_overview"]

c1, c2, c3 = st.columns(3)
with c1:
    org = st.selectbox("Organisation", ctx["cfg"]["orgs"])
with c2:
    template_id = st.selectbox("Report template", report_ids,
                               format_func=lambda t: templates[t]["name"])
with c3:
    org_records = ctx["records"][ctx["records"]["org"] == org]
    data, period = period_filter(org_records)

template = templates[template_id]
st.subheader(template["name"])
st.caption(f"For: {template.get('audience', '')} · {org} · {period} · "
           f"{template.get('description', '')}")
st.info(f"Counts from 1 to {THRESHOLD - 1} are shown as \"<{THRESHOLD}\" to protect clients "
        "in small groups. Some larger cells are hidden too, so hidden numbers can't be "
        "worked out from totals.", icon="🛡️")

results = build_report(data, template, ctx["fields"])

st.download_button(
    "Download report (CSV)",
    data=report_to_csv(results),
    file_name=re.sub(r"[^A-Za-z0-9]+", "_", f"{template_id} {org} {period}").strip("_") + ".csv",
    mime="text/csv",
)

for r in results:
    st.markdown(f"**{r['label']}**")
    st.dataframe(r["display"], width="content")
    if r["note"]:
        st.caption(r["note"])
