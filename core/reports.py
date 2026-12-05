"""Build report tables from intake records + a template in config/report_templates.toml.

Every table that leaves this module is already suppressed:
  - `display`: text table for the screen / CSV export, small numbers shown as "<5"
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
        else:
            raise ValueError(f"Unknown operator {op!r} in report config")
        # .loc + bool: on an empty table, df[keep] would select columns instead of rows.
        df = df.loc[keep.astype(bool)]
    return df


def _explode(df, name, fields):
    """For a multiselect field, give each chosen option its own row (so it can be grouped)."""
    if fields.get(name, {}).get("type") != "multiselect":
        return df
    df = df.assign(**{name: df[name].fillna("").str.split(";")}).explode(name)
    return df[df[name] != ""]


def _categories(fields, name, df):
    """Row/column order: the config's option order, so empty categories still show as 0."""
    options = fields.get(name, {}).get("options")
    return list(options) if options else sorted(df[name].dropna().unique())


OVERALL = "All clients"  # row label for single-value indicators (no breakdown, no Total row)
COUNT_COL = "Clients"    # column header for counts; "Total" is only used for sums and totals


def _table(df, fields, by=None, split=None, value=None, column=COUNT_COL):
    """Count rows (or sum `value`) by `by` (rows) and `split` (columns), with Total row/column.

    With no `by` the table is one cell, labelled OVERALL (a "Total" row would just repeat it).
    """
    df = df.assign(_v=df[value] if value else 1)
    if not by:
        return pd.DataFrame({column: [df["_v"].sum()]}, index=[OVERALL]).astype(int)

    df = _explode(df, by, fields)
    rows = _categories(fields, by, df)
    if split:
        df = _explode(df, split, fields)
        cols = _categories(fields, split, df)
        t = df.groupby([by, split])["_v"].sum().unstack(fill_value=0) if len(df) else pd.DataFrame()
        t = t.reindex(index=rows, columns=cols, fill_value=0)
        t["Total"] = t.sum(axis=1)
    else:
        t = df.groupby(by)["_v"].sum().reindex(rows, fill_value=0).to_frame(column)
    t.loc["Total"] = t.sum()
    t.index.name = None
    t.columns.name = None
    return t.astype(int)


def _drop_empty(counts, hide):
    """Drop rows/columns named in `hide` (e.g. "None") when they hold no clients at all.

    Only empty ones are dropped, so the Total still adds up. Used on COUNT tables; sums and
    percentages reuse the rows that survive here so everything stays lined up.
    """
    inner_cols = [c for c in counts.columns if c != "Total"]
    inner_rows = [r for r in counts.index if r != "Total"]
    rows = [r for r in inner_rows if r in hide and (counts.loc[r, inner_cols] == 0).all()]
    cols = [c for c in inner_cols if c in hide and (counts.loc[inner_rows, c] == 0).all()]
    return counts.drop(index=rows, columns=cols)


def _hide(ind):
    """Categories to leave out when empty. Config key `hide_if_zero`, default ["None"]."""
    return ind.get("hide_if_zero", ["None"])


def _chart(values, mask):
    """Numbers safe for charts: hidden cells -> NaN, Total row/column removed."""
    safe = values.astype(float).mask(mask)
    return safe.drop(index="Total", errors="ignore").drop(columns="Total", errors="ignore")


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
    return to_display(values, mask), _chart(values, mask)  # hidden sums show as "hidden"


def _label(count, hide):
    """One count as text: "<5" only if it really is 1-4, "hidden" if hidden for another reason."""
    if not hide:
        return f"{count:,}"
    return "<5" if 0 < count < THRESHOLD else "hidden"


def _percent(df, ind, fields):
    by = ind.get("by")
    den = _drop_empty(_table(df, fields, by), _hide(ind))[COUNT_COL]
    num = _table(apply_where(df, ind["numerator_where"]), fields, by)[COUNT_COL]
    num = num.reindex(den.index, fill_value=0)
    num_mask = suppression_mask(num.to_frame())[COUNT_COL]
    den_mask = suppression_mask(den.to_frame())[COUNT_COL]
    # Also hide when the "did NOT" group is 1-4 people (e.g. 38 of 40 reveals 2 people).
    rest = den - num
    rest_small = (rest > 0) & (rest < THRESHOLD)
    hide = num_mask | den_mask | rest_small

    pct = (num / den.where(den > 0) * 100).round(1)
    display = pd.DataFrame(index=den.index)
    display["%"] = [("hidden" if hide[i] else ("" if pd.isna(pct[i]) else f"{pct[i]:.0f}%"))
                    for i in den.index]
    display["Clients"] = [_label(num[i], num_mask[i] or rest_small[i]) for i in den.index]
    display["Out of"] = [_label(den[i], den_mask[i]) for i in den.index]
    chart = pct.mask(hide).to_frame("%").drop(index="Total", errors="ignore")
    return display, chart


def _share(df, ind, fields):
    counts = _drop_empty(_table(df, fields, ind.get("by")), _hide(ind))
    mask = suppression_mask(counts, THRESHOLD)[COUNT_COL]
    total = counts[COUNT_COL].iloc[-1]  # the Total row (or the single overall row)
    pct = (counts[COUNT_COL] / total * 100).round(1) if total else counts[COUNT_COL] * 0.0
    display = pd.DataFrame(index=counts.index)
    display["% of total"] = ["hidden" if mask[i] else f"{pct[i]:.0f}%" for i in counts.index]
    chart = pct.mask(mask).to_frame("% of total").drop(index="Total", errors="ignore")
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
            "how": describe(ind),
            "note": ind.get("note", ""), "display": display, "chart": chart,
        })
    return results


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


def report_to_csv(results):
    """One long CSV of the SUPPRESSED display tables: indicator, row, column, value."""
    rows = []
    for r in results:
        for row_name, row in r["display"].iterrows():
            for col_name, value in row.items():
                rows.append({"indicator_id": r["id"], "indicator": r["label"],
                             "row": row_name, "column": col_name, "value": value})
    return pd.DataFrame(rows).to_csv(index=False)
