"""Reports: one organisation's DSD / donor report for a period, built from a config template."""
import re

import streamlit as st

from core.anonymise import THRESHOLD
from core.export import report_to_xlsx
from core.reports import (HIDDEN_NOTE, KEY_TEXT, build_report, describe_period, has_hidden,
                          headline_value, percent_caption)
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
fy_start = ctx["cfg"].get("financial_year_start_month", 4)
with c2:
    # Each report allows its own periods (TOML key `periods`): DSD = quarters only.
    kinds = templates[template_id].get("periods", ["quarter"]) if template_id else []
    data, period = period_filter(org_records, kinds, fy_start,
                                 placeholder="Choose a period" if template_id else "Choose a report first",
                                 disabled=not template_id)

if not (template_id and period):
    st.caption("Choose a report and a period to build the report.")
    st.stop()

template = templates[template_id]

# One short line instead of a heading + info box: who it's for, what it's built from.
when = describe_period(period, fy_start)
st.caption(
    f"For **{template.get('audience', '')}** · Built from **{len(data):,}** intake records "
    f"captured by **{org}** in **{when}** · Counts from 1 to {THRESHOLD - 1} show as "
    f"\"<{THRESHOLD}\"",
    help="Small groups are never shown, so clients can't be identified. " + KEY_TEXT,
)

results = build_report(data, template, ctx["fields"])

c3.download_button(
    "Download",
    data=report_to_xlsx(results, template["name"],
                        f"For {template.get('audience', '')} · {org} · {when} · "
                        f"built from {len(data):,} intake records"),
    file_name=re.sub(r"[^A-Za-z0-9]+", "_", f"{template_id} {org} {period}").strip("_") + ".xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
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

# ---------- The report as a grid of cards, 3 across (fits on about one screen) ----------
CARD_HEIGHT = 400  # same height for every card, so the rows line up
WIDTH = {"two_way": 2, "breakdown": 1, "single": 1}  # a wide age x sex table takes 2 of 3 columns


def grid_rows(items, per_row=3):
    """Group results into rows whose widths add up to at most `per_row`."""
    rows, row, used = [], [], 0
    for r in items:
        w = WIDTH[r["shape"]]
        if used + w > per_row:
            rows.append(row)
            row, used = [], 0
        row.append(r)
        used += w
    return rows + ([row] if row else [])


def card(r):
    """One indicator in a bordered box: section, title, the (already suppressed) numbers, how."""
    with st.container(border=True, height=CARD_HEIGHT):
        st.caption(r["section"].upper())
        st.markdown(f"**{r['label']}**")
        if r["shape"] == "single":
            st.metric(r["label"], headline_value(r) or "–", label_visibility="collapsed")
            if r["type"] == "percent":
                st.caption(percent_caption(r["display"].iloc[-1]))
        else:
            st.table(r["display"])  # st.table wraps long labels instead of cutting them off
            if has_hidden(r):
                st.caption(HIDDEN_NOTE)
        st.caption(r["how"] + (f" {r['note']}" if r["note"] else ""))


for row in grid_rows(results):
    widths = [WIDTH[r["shape"]] for r in row]
    columns = st.columns(widths + [3 - sum(widths)] if sum(widths) < 3 else widths)
    for column, r in zip(columns, row):
        with column:
            card(r)
