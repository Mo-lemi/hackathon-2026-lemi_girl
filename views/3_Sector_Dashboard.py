"""Sector Dashboard: all organisations combined, percentages only, suppressed."""
import pandas as pd
import streamlit as st

from core.reports import build_report, overall_row, share_trend
from core.ui import period_filter, setup

ctx = setup("Sector Dashboard")
template = ctx["templates"]["sector_overview"]
fields = ctx["fields"]

st.title("Sector Dashboard")
st.write("Anonymised sector-wide trends, for funding advocacy. "
         "Percentages only. Any group smaller than 5 is hidden.")

data, period = period_filter(ctx["records"], template.get("periods", ["quarter", "year", "all"]),
                             ctx["cfg"].get("financial_year_start_month", 4))
if period is None:
    st.caption("Choose a period to see the dashboard.")
    st.stop()
st.caption(f"Sector-wide insights · {period}")

results = build_report(data, template, fields)
percents = [r for r in results if r["type"] == "percent"]
shares = [r for r in results if r["type"] == "share"]

# Headline quality indicators.
cols = st.columns(max(len(percents), 1))
for col, r in zip(cols, percents):
    col.metric(r["label"], overall_row(r)["%"] or "n/a",
               help=f"Out of {overall_row(r)['Out of']} clients")

# How cases break down (each bar is a % of the clients).
chart_cols = st.columns(2)
for i, r in enumerate(shares):
    with chart_cols[i % 2]:
        st.markdown(f"**{r['label']}** (% of clients)")
        st.bar_chart(r["chart"], horizontal=True, y_label="", x_label="%")
        if r["multi"]:
            st.caption("A client can have more than one, so the bars add up to more than 100%.")
        hidden = r["chart"].index[r["chart"].iloc[:, 0].isna()].tolist()
        if hidden:
            st.caption("Hidden (fewer than 5): " + ", ".join(hidden))

# Trend of the quality indicators per quarter (suppressed per quarter).
st.subheader("Trend by quarter")
st.caption("Service quality across the sector, all quarters (not only the period chosen above). "
           "Higher is better. A gap means too few clients that quarter to show safely.")
# Only "higher is better" service measures (indicators with `trend = false` are left out).
percent_only = {"indicators": [i for i in template["indicators"]
                               if i["type"] == "percent" and i.get("trend", True)]}
trend = {}  # {indicator label: {quarter: %}}
for quarter, q_data in ctx["records"].groupby("quarter"):
    for r in build_report(q_data, percent_only, fields):
        # Read the already-suppressed Total; "hidden" becomes a gap in the line.
        shown = overall_row(r)["%"]
        trend.setdefault(r["short_label"], {})[quarter] = (
            float(shown.rstrip("%")) if shown.endswith("%") else None)
st.line_chart(pd.DataFrame(trend).sort_index(), y_label="%")

# One intake field at a time (all of them on one chart would be ~40 unreadable lines).
st.subheader("What changes over time")
choices = dict(template.get("trend_fields", []))  # field name -> name in the dropdown
if choices:
    field = st.selectbox("Show trend for", list(choices), format_func=choices.get)
    st.line_chart(share_trend(ctx["records"], field, fields), y_label="% of clients")
    note = ("A client can have more than one, so the lines can add up to more than 100%. "
            if fields[field]["type"] == "multiselect" else "")
    st.caption(f"% of clients in each group, per quarter, all organisations. {note}"
               "A gap means fewer than 5 clients in that group that quarter.")
