"""Build report tables from intake records + a template in config/report_templates.toml.

Every table that leaves this module is already suppressed:
  - `display`: text table for the screen / Excel export, small numbers shown as "<5"
  - `chart`:   numbers for charts, with hidden cells set to empty (NaN) and no Total row
The raw, unsuppressed numbers never leave this module.
"""
import tomllib
from pathlib import Path

import pandas as pd

from core.anonymise import THRESHOLD, is_small, suppression_mask, to_display

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"


# ---------- config ----------
def _load_toml(name):
    with open(CONFIG_DIR / name, "rb") as f:
        return tomllib.load(f)


def load_intake_config():
    return _load_toml("intake_fields.toml")


def load_templates():
    return _load_toml("report_templates.toml")["templates"]


def field_lookup(intake_cfg):
    """Field name -> field config, e.g. fields["sex"]["options"]."""
    return {f["name"]: f for f in intake_cfg["fields"]}


# ---------- periods ----------
def add_periods(df, fy_start_month=4):
    """Add month, financial_year and quarter columns (DSD year starts in April)."""
    out = df.copy()
    d = pd.to_datetime(out["intake_date"])
    fy_year = d.dt.year - (d.dt.month < fy_start_month).astype(int)
    out["month"] = d.dt.strftime("%Y-%m")
    out["financial_year"] = fy_year.astype(str) + "/" + ((fy_year + 1) % 100).astype(str).str.zfill(2)
    quarter_no = (d.dt.month - fy_start_month) % 12 // 3 + 1
    out["quarter"] = out["financial_year"] + " Q" + quarter_no.astype(str)
    return out


def quarter_months(quarter, fy_start_month=4):
    """ "2026/27 Q3" -> "Oct–Dec 2026" (DSD year starts in April, so Q4 is Jan–Mar of the next year)."""
    fy, q = quarter.split(" Q")
    first = fy_start_month + (int(q) - 1) * 3        # month number, may go past 12
    year = int(fy[:4]) + (first - 1) // 12
    start, end = (first - 1) % 12 + 1, (first + 1) % 12 + 1
    names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    return f"{names[start - 1]}–{names[end - 1]} {year}"


ALL_PERIODS = "All periods"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _year_done(fy, fy_start_month, today):
    """True once the financial year "2026/27" has ended (for April starts: after 31 Mar 2027)."""
    end_year = int(fy[:4]) + (1 if fy_start_month > 1 else 0)
    end_month = (fy_start_month - 2) % 12 + 1  # the month before the start month
    return (today.year, today.month) > (end_year, end_month)


def period_options(records, kinds, fy_start_month=4, today=None):
    """Periods a report can be built for, in dropdown order.

    `kinds` comes from the template's `periods` key: "quarter" (DSD reports per quarter),
    "year" (a financial year: "2026/27 full year", or "2026/27 so far" while it is still
    running) and "all" (everything, only for the Sector Dashboard).
    """
    from datetime import date
    today = today or date.today()
    # The current quarter and year are always listed, so a new org with no records yet can
    # still build (an empty) report for "this quarter".
    now = add_periods(pd.DataFrame({"intake_date": [today.isoformat()]}), fy_start_month).iloc[0]
    options = []
    if "quarter" in kinds:
        options += sorted(set(records["quarter"]) | {now["quarter"]}, reverse=True)
    if "year" in kinds:
        for fy in sorted(set(records["financial_year"]) | {now["financial_year"]}, reverse=True):
            done = _year_done(fy, fy_start_month, today)
            options.append(f"{fy} {'full year' if done else 'so far'}")
    if "all" in kinds:
        options.append(ALL_PERIODS)
    return options


def filter_period(records, period):
    """Keep the records of one period label from period_options()."""
    if period == ALL_PERIODS:
        return records
    if period.endswith((" full year", " so far")):
        return records[records["financial_year"] == period.split(" ")[0]]
    return records[records["quarter"] == period]


def describe_period(period, fy_start_month=4):
    """Period label -> the months it covers, for the line above a report.
    "2026/27 Q3" -> "2026/27 Q3 (Oct–Dec 2026)"; "2026/27 full year" -> "... (Apr 2026–Mar 2027)"."""
    if period == ALL_PERIODS:
        return "all periods"
    if period.endswith((" full year", " so far")):
        fy = period.split(" ")[0]
        start = f"{MONTHS[fy_start_month - 1]} {fy[:4]}"
        end_year = int(fy[:4]) + (1 if fy_start_month > 1 else 0)
        end = f"{MONTHS[(fy_start_month - 2) % 12]} {end_year}"
        return f"{period} ({start}–{end})" if period.endswith("full year") else f"{period} (from {start})"
    return f"{period} ({quarter_months(period, fy_start_month)})"


# ---------- filtering and grouping ----------
def apply_where(df, where):
    """Keep rows that match every [field, operator, value] condition."""
    for name, op, value in where or []:
        col = df[name]
        if op == "==":
            keep = col == value
        elif op == "!=":
            keep = col != value
        elif op == "<=":
            keep = col <= value
        elif op == ">=":
            keep = col >= value
        elif op == "<":
            keep = col < value
        elif op == ">":
            keep = col > value
        elif op == "in":
            keep = col.isin(value)
        elif op == "contains":  # multiselect stored as "A;B;C"
            keep = col.fillna("").str.split(";").apply(lambda items: value in items)
        elif op == "count >=":  # multiselect: at least `value` options ticked
            keep = col.fillna("").str.split(";").apply(lambda items: len([i for i in items if i]) >= value)
        else:
            raise ValueError(f"Unknown operator {op!r} in report config")
        # .loc + bool: on an empty table, df[keep] would select columns instead of rows.
        df = df.loc[keep.astype(bool)]
    return df


def _explode(df, name, fields):
    """For a multiselect field, give each chosen option its own row (so it can be grouped)."""
    if not _is_multi(fields, name):
        return df
    df = df.assign(**{name: df[name].fillna("").str.split(";")}).explode(name)
    return df[df[name] != ""]


def _is_multi(fields, name):
    return fields.get(name, {}).get("type") == "multiselect"


def _categories(fields, name, df):
    """Row/column order: the config's option order, so empty categories still show as 0."""
    options = fields.get(name, {}).get("options")
    return list(options) if options else sorted(df[name].dropna().unique())


OVERALL = "All clients"  # row label for single-value indicators (no breakdown, no Total row)
COUNT_COL = "Clients"    # column header for counts; "Total" is only used for sums and totals
# Bottom row of a breakdown by a multiselect field (e.g. forms of abuse). A client who ticked
# two options is in two rows, so adding the rows up would count them twice: this row is the
# number of clients instead, each counted once. It is NOT the sum of the rows above it.
CLIENTS_ROW = "All clients (each counted once)"
BOTTOM_ROWS = ("Total", CLIENTS_ROW)


def _table(df, fields, by=None, split=None, value=None, column=COUNT_COL):
    """Count rows (or sum `value`) by `by` (rows) and `split` (columns), with Total row/column.

    With no `by` the table is one cell, labelled OVERALL (a "Total" row would just repeat it).

    Totals are worked out from the records themselves, never by adding up the cells, so a
    client who ticked several options of a multiselect field is still counted once in them.
    When `by` is a multiselect the bottom row is called CLIENTS_ROW, not "Total".
    """
    df = df.assign(_v=df[value] if value else 1)
    if not by:
        return pd.DataFrame({column: [df["_v"].sum()]}, index=[OVERALL]).astype(int)

    by_rows = _explode(df, by, fields)  # one row per (client, option of `by`)
    rows = _categories(fields, by, by_rows)
    if split:
        both = _explode(by_rows, split, fields)
        cols = _categories(fields, split, both)
        t = both.groupby([by, split])["_v"].sum().unstack(fill_value=0) if len(both) else pd.DataFrame()
        t = t.reindex(index=rows, columns=cols, fill_value=0)
        t["Total"] = by_rows.groupby(by)["_v"].sum().reindex(rows, fill_value=0)
        bottom = _explode(df, split, fields).groupby(split)["_v"].sum().reindex(cols, fill_value=0)
        bottom["Total"] = df["_v"].sum()
    else:
        t = by_rows.groupby(by)["_v"].sum().reindex(rows, fill_value=0).to_frame(column)
        bottom = pd.Series({column: df["_v"].sum()})
    t.loc[CLIENTS_ROW if _is_multi(fields, by) else "Total"] = bottom
    t.index.name = None
    t.columns.name = None
    return t.astype(int)


def _drop_empty(counts, hide):
    """Drop rows/columns named in `hide` (e.g. "None") when they hold no clients at all.

    Only empty ones are dropped, so the Total still adds up. Used on COUNT tables; sums and
    percentages reuse the rows that survive here so everything stays lined up.
    """
    inner_cols = [c for c in counts.columns if c != "Total"]
    inner_rows = [r for r in counts.index if r not in BOTTOM_ROWS]
    rows = [r for r in inner_rows if r in hide and (counts.loc[r, inner_cols] == 0).all()]
    cols = [c for c in inner_cols if c in hide and (counts.loc[inner_rows, c] == 0).all()]
    return counts.drop(index=rows, columns=cols)


def _hide(ind):
    """Categories to leave out when empty. Config key `hide_if_zero`, default ["None"]."""
    return ind.get("hide_if_zero", ["None"])


def _chart(values, mask):
    """Numbers safe for charts: hidden cells -> NaN, Total row/column removed."""
    safe = values.astype(float).mask(mask)
    return safe.drop(index=list(BOTTOM_ROWS), errors="ignore").drop(columns="Total", errors="ignore")


# ---------- indicators ----------
def _count(df, ind, fields):
    counts = _drop_empty(_table(df, fields, ind.get("by"), ind.get("split")), _hide(ind))
    mask = suppression_mask(counts, THRESHOLD)
    return to_display(counts, mask, is_small(counts)), _chart(counts, mask)


def _sum(df, ind, fields):
    by, split = ind.get("by"), ind.get("split")
    # Hide a sum when FEWER THAN 5 PEOPLE contribute to it, not when the sum itself is small.
    people = _drop_empty(_table(df, fields, by, split, column="Total"), _hide(ind))
    values = _table(df, fields, by, split, value=ind["field"], column="Total")
    values = values.reindex(index=people.index, columns=people.columns)
    mask = suppression_mask(people, THRESHOLD)
    if ind.get("people"):
        # The sum itself counts people (e.g. children), so 1-4 of them is a small group too.
        small = is_small(values)
        mask = mask | suppression_mask(values, THRESHOLD)
        return to_display(values, mask, small & ~suppression_mask(people, THRESHOLD)), _chart(values, mask)
    return to_display(values, mask), _chart(values, mask)  # hidden sums show as "hidden"


def _label(count, hide):
    """One count as text: "<5" only if it really is 1-4, "hidden" if hidden for another reason."""
    if not hide:
        return f"{count:,}"
    return "<5" if 0 < count < THRESHOLD else "hidden"


TOO_FEW = "too few"  # fewer than 5 clients in the group: no % at all


def _round_down5(x):
    return int(x // 5 * 5)


def _round_up5(x):
    return int(-(-x // 5) * 5)


def _percent(df, ind, fields):
    """% of clients (matching `where`) who also match `numerator_where`.

    Each row splits its clients into "did" (num) and "did not" (rest). Both must stay safe:
    "18 of 21 seen within 48h" would also tell you 3 were NOT, a group under 5. So the
    did / did-not / out-of numbers go through the same suppression as a count table (Total
    row and column included, so nothing can be worked out by subtracting).

    A hidden % is shown as a SAFE RANGE when we can: if only the "did not" group is 1-4,
    the true % is at least (out of - 4) / out of, e.g. 21 clients -> "80% or more". That says
    no more than "<5" does in a count table. Rows with no clients at all are left out.
    """
    by = ind.get("by")
    den = _drop_empty(_table(df, fields, by), _hide(ind))[COUNT_COL]
    num = _table(apply_where(df, ind["numerator_where"]), fields, by)[COUNT_COL]
    num = num.reindex(den.index, fill_value=0)
    # Drop "0 out of 0" category rows; the overall row always stays (it may say 0).
    keep = [i for i in den.index if den[i] > 0 or i in BOTTOM_ROWS or i == OVERALL]
    den, num = den[keep], num[keep]
    rest = den - num

    t = pd.DataFrame({"did": num, "did_not": rest, "Total": den})
    mask = suppression_mask(t, THRESHOLD)
    small = is_small(t)

    pct = (num / den.where(den > 0) * 100).round(1)
    shown_pct, shown_num, hide = [], [], []
    for i in den.index:
        n, r, d = num[i], rest[i], den[i]
        if d == 0:
            shown_pct.append(""); shown_num.append("0"); hide.append(False)
        elif mask.at[i, "Total"] or (small.at[i, "did"] and small.at[i, "did_not"]):
            # Too few: under 5 clients, or both groups under 5. Otherwise hidden to protect
            # a neighbouring row.
            tiny = d < THRESHOLD or (small.at[i, "did"] and small.at[i, "did_not"])
            shown_pct.append(TOO_FEW if tiny else "hidden")
            shown_num.append(_label(n, True)); hide.append(True)
        elif not mask.at[i, "did"]:
            shown_pct.append(f"{pct[i]:.0f}%"); shown_num.append(f"{n:,}"); hide.append(False)
        elif small.at[i, "did"]:  # only 1-4 did: the true % is at most 4 / d
            shown_pct.append(f"{_round_up5((THRESHOLD - 1) / d * 100)}% or less")
            shown_num.append("<5"); hide.append(True)
        elif small.at[i, "did_not"]:  # only 1-4 did not: the true % is at least (d - 4) / d
            shown_pct.append(f"{_round_down5((d - THRESHOLD + 1) / d * 100)}% or more")
            shown_num.append(f"{d - THRESHOLD + 1:,} or more"); hide.append(True)
        else:  # hidden only to protect a neighbouring row
            shown_pct.append("hidden"); shown_num.append("hidden"); hide.append(True)

    display = pd.DataFrame(index=den.index)
    display["%"] = shown_pct
    display["Clients"] = shown_num
    display["Out of"] = [_label(den[i], mask.at[i, "Total"]) for i in den.index]
    chart = pct.mask(pd.Series(hide, index=den.index)).to_frame("%")
    chart = chart.drop(index=list(BOTTOM_ROWS), errors="ignore")
    return display, chart


SHARE_COL = "% of clients"


def _share(df, ind, fields):
    """% of clients in each category. For a multiselect field a client can be in several
    rows, so the rows add up to more than 100% (the bottom row is still 100% of clients)."""
    counts = _drop_empty(_table(df, fields, ind.get("by")), _hide(ind))
    mask = suppression_mask(counts, THRESHOLD)[COUNT_COL]
    total = counts[COUNT_COL].iloc[-1]  # number of clients: the bottom row (or the single row)
    pct = (counts[COUNT_COL] / total * 100).round(1) if total else counts[COUNT_COL] * 0.0
    display = pd.DataFrame(index=counts.index)
    display[SHARE_COL] = ["hidden" if mask[i] else f"{pct[i]:.0f}%" for i in counts.index]
    chart = pct.mask(mask).to_frame(SHARE_COL).drop(index=list(BOTTOM_ROWS), errors="ignore")
    return display, chart


BUILDERS = {"count": _count, "sum": _sum, "percent": _percent, "share": _share}


def build_report(records, template, fields):
    """Return one dict per indicator, ready for the page. Tables are already suppressed.

    shape: "single" (one number), "breakdown" (`by` only) or "two_way" (`by` + `split`).
    """
    results = []
    for ind in template["indicators"]:
        data = apply_where(records, ind.get("where"))
        display, chart = BUILDERS[ind["type"]](data, ind, fields)
        shape = "two_way" if ind.get("split") else ("breakdown" if ind.get("by") else "single")
        results.append({
            "id": ind["id"], "label": ind["label"], "type": ind["type"], "shape": shape,
            "short_label": ind.get("short_label", ind["label"]),
            "section": ind.get("section", "Other"),
            "headline": bool(ind.get("headline", False)),
            "multi": _is_multi(fields, ind.get("by")),  # rows can add up to more than the clients
            "trend": ind.get("trend", True),
            "how": describe(ind),
            "note": ind.get("note", ""), "display": display, "chart": chart,
        })
    return results


def share_trend(records, field, fields):
    """% of clients in each option of `field`, per quarter: quarters as rows, options as
    columns (ready for st.line_chart). Built with the same suppressed share as the dashboard
    bars, so a group under 5 is a gap (NaN), never a number. "None" options are left out."""
    ind = {"id": "trend", "label": "", "type": "share", "by": field}
    rows = {}
    for quarter, data in records.groupby("quarter"):
        chart = build_report(data, {"indicators": [ind]}, fields)[0]["chart"]
        rows[quarter] = chart.iloc[:, 0]
    options = [o for o in fields[field]["options"] if o != "None"]
    trend = pd.DataFrame(rows).T.reindex(columns=options).sort_index()
    trend.index.name = None
    return trend


def overall_row(result):
    """The row with the overall figure: the Total row, or the only row of a single value."""
    return result["display"].iloc[-1]


def headline_value(result):
    """One already-suppressed figure for a headline card, e.g. "174", "<5" or "62%"."""
    row = overall_row(result)
    for column in ("%", "Total"):  # percent -> the %, two-way or sum -> the Total column
        if column in row.index:
            return row[column]
    return row.iloc[0]


# ---------- "How this is counted" ----------
OPERATORS = {"==": "is", "!=": "is not", "<=": "is at most", ">=": "is at least",
             "<": "is under", ">": "is over", "in": "is one of", "contains": "include"}


def _words(name):
    """Field name -> plain words: "hours_to_first_service" -> "hours to first service"."""
    return name.replace("_", " ")


def _conditions(where):
    parts = []
    for name, op, value in where or []:
        if isinstance(value, list):
            value = ", ".join(map(str, value[:-1])) + " or " + str(value[-1]) if len(value) > 1 else value[0]
        if op == "count >=":
            parts.append(f"at least {value} {_words(name)} options are ticked")
        else:
            parts.append(f"{_words(name)} {OPERATORS.get(op, op)} {value}")
    return " and ".join(parts)


def describe(ind):
    """Plain-English "How this is counted" sentence, built from the indicator's config.

    A template can write its own sentence instead with the key `how`.
    """
    if ind.get("how"):
        return ind["how"]
    where = _conditions(ind.get("where"))
    records = f"records where {where}" if where else "all records"
    kind = ind["type"]
    if kind == "count":
        text = records[0].upper() + records[1:]
    elif kind == "sum":
        text = f"Sum of {_words(ind['field'])}, for {records}"
    elif kind == "percent":
        text = (f"Records where {_conditions(ind['numerator_where'])}, "
                f"as a % of {records}")
    else:  # share
        text = f"Share of {records}"
    by = [_words(b) for b in (ind.get("by"), ind.get("split")) if b]
    if by:
        text += (", split by " if kind == "share" else ", by ") + " and ".join(by)
    return text + "."


# ---------- plain-English labels for the page and the Excel file ----------
KEY_TEXT = ('Counts from 1 to 4 show as "<5". "hidden" = showing it would let you work out a '
            'group smaller than 5. "too few" = fewer than 5 clients, so no % is shown. '
            '"80% or more" = the exact % would reveal a group smaller than 5.')
HIDDEN_NOTE = '"hidden" = showing it would let you work out a group smaller than 5.'


def has_hidden(result):
    """True if any cell of this result's table says "hidden" (the page then explains it)."""
    return (result["display"] == "hidden").to_numpy().any()


def percent_caption(row):
    """The line under a single % card, e.g. "18 of 21 clients" or, for a safe range,
    "All but fewer than 5 of 21 clients"."""
    pct, out_of = row["%"], row["Out of"]
    if pct.endswith("% or more"):
        return f"All but fewer than 5 of {out_of} clients"
    if pct.endswith("% or less"):
        return f"Fewer than 5 of {out_of} clients"
    if pct == TOO_FEW:
        return "Too few clients this period to show a % safely"
    if pct == "hidden":
        return HIDDEN_NOTE
    return f"{row['Clients']} of {out_of} clients"
