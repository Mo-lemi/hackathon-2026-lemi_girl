"""Reports: one organisation's DSD / donor report for a period, built from a config template."""
import re

import streamlit as st

from core.anonymise import THRESHOLD
from core.reports import build_report, headline_value, quarter_months, report_to_csv
from core.ui import period_filter, setup

ctx = setup("Reports")
templates = ctx["templates"]

st.title("Reports")
st.write("Build a DSD or donor report from your organisation's intake records.")

# The sector template is for the dashboard, not for one organisation's report.
report_ids = [t for t in templates if t != "sector_overview"]

# Only the signed-in organisation's records, ever. Both boxes start empty.
org = ctx["org"]
org_records = ctx["records"][ctx["records"]["org"] == org]
# One row: Report | Period | Download (the download button fills in once a report is built).
c1, c2, c3 = st.columns([2, 2, 1], vertical_alignment="bottom")
with c1:
    template_id = st.selectbox("Report", report_ids, index=None, placeholder="Choose a report",
                               format_func=lambda t: templates[t]["name"])
with c2:
    data, period = period_filter(org_records, placeholder="Choose a period")

if not (template_id and period):
    st.caption("Choose a report and a period to build the report.")
    st.stop()

template = templates[template_id]

# One short line instead of a heading + info box: who it's for, what it's built from.
if period == "All periods":
    when = "all periods"
else:
    when = f"{period} ({quarter_months(period, ctx['cfg'].get('financial_year_start_month', 4))})"
st.caption(
    f"For **{template.get('audience', '')}** · Built from **{len(data):,}** intake records "
    f"captured by **{org}** in **{when}** · Counts from 1 to {THRESHOLD - 1} show as "
    f"\"<{THRESHOLD}\"",
    help="Small numbers are hidden so clients in small groups can't be identified. Cells marked "
         "\"hidden\" may be bigger: they are hidden so a \"<5\" can't be worked out from a total.",
)

results = build_report(data, template, ctx["fields"])

c3.download_button(
    "Download",
    data=report_to_csv(results),
    file_name=re.sub(r"[^A-Za-z0-9]+", "_", f"{template_id} {org} {period}").strip("_") + ".csv",
    mime="text/csv",
    icon=":material/download:",
    width="stretch",
)

# Summary cards: the indicators marked `headline = true` in the template. The values come from
# the already-suppressed tables, so a small number shows as "<5" here too.
headlines = [r for r in results if r["headline"]]
if headlines:
    for col, r in zip(st.columns(len(headlines)), headlines):
        col.metric(r["short_label"], headline_value(r) or "–", help=r["how"], border=True)
st.divider()

for r in results:
    st.markdown(f"**{r['label']}**")
    st.dataframe(r["display"], width="content")
    if r["note"]:
        st.caption(r["note"])
