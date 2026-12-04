"""Build report tables from intake records + a template in config/report_templates.toml.

Every table that leaves this module is already suppressed:
  - `display`: text table for the screen / CSV export, small numbers shown as "<5"
  - `chart`:   numbers for charts, with hidden cells set to empty (NaN) and no Total row
The raw, unsuppressed numbers never leave this module.
"""
import tomllib
from pathlib import Path

import pandas as pd

from core.anonymise import THRESHOLD, suppression_mask, to_display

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


def _table(df, fields, by=None, split=None, value=None, column="Count"):
    """Count rows (or sum `value`) by `by` (rows) and `split` (columns), with Total row/column."""
    df = df.assign(_v=df[value] if value else 1)
    if not by:
        return pd.DataFrame({column: [df["_v"].sum()]}, index=["Total"])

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


def _chart(values, mask):
    """Numbers safe for charts: hidden cells -> NaN, Total row/column removed."""
    safe = values.astype(float).mask(mask)
    return safe.drop(index="Total", errors="ignore").drop(columns="Total", errors="ignore")


# ---------- indicators ----------
def _count(df, ind, fields):
    counts = _table(df, fields, ind.get("by"), ind.get("split"))
    mask = suppression_mask(counts, THRESHOLD)
    return to_display(counts, mask), _chart(counts, mask)


def _sum(df, ind, fields):
    by, split = ind.get("by"), ind.get("split")
    values = _table(df, fields, by, split, value=ind["field"], column="Total")
    # Hide a sum when FEWER THAN 5 PEOPLE contribute to it, not when the sum itself is small.
    people = _table(df, fields, by, split, column="Total")
    mask = suppression_mask(people, THRESHOLD)
    return to_display(values, mask, hidden_label="hidden (<5 clients)"), _chart(values, mask)


def _percent(df, ind, fields):
    by = ind.get("by")
    num = _table(apply_where(df, ind["numerator_where"]), fields, by)["Count"]
    den = _table(df, fields, by)["Count"]
    num_mask = suppression_mask(num.to_frame())["Count"]
    den_mask = suppression_mask(den.to_frame())["Count"]
    # Also hide when the "did NOT" group is 1-4 people (e.g. 38 of 40 reveals 2 people).
    rest = den - num
    rest_small = (rest > 0) & (rest < THRESHOLD)
    hide = num_mask | den_mask | rest_small

    pct = (num / den.where(den > 0) * 100).round(1)
    display = pd.DataFrame(index=den.index)
    display["%"] = [("hidden" if hide[i] else ("" if pd.isna(pct[i]) else f"{pct[i]:.0f}%"))
                    for i in den.index]
    display["Clients"] = ["<5" if (num_mask[i] or rest_small[i]) else f"{num[i]:,}" for i in den.index]
    display["Out of"] = ["<5" if den_mask[i] else f"{den[i]:,}" for i in den.index]
    chart = pct.mask(hide).to_frame("%").drop(index="Total", errors="ignore")
    return display, chart


def _share(df, ind, fields):
    counts = _table(df, fields, ind.get("by"))
    mask = suppression_mask(counts, THRESHOLD)["Count"]
    total = counts.loc["Total", "Count"]
    pct = (counts["Count"] / total * 100).round(1) if total else counts["Count"] * 0.0
    display = pd.DataFrame(index=counts.index)
    display["% of total"] = ["hidden" if mask[i] else f"{pct[i]:.0f}%" for i in counts.index]
    chart = pct.mask(mask).to_frame("% of total").drop(index="Total", errors="ignore")
    return display, chart


BUILDERS = {"count": _count, "sum": _sum, "percent": _percent, "share": _share}


def build_report(records, template, fields):
    """Return one dict per indicator: id, label, type, note, display, chart."""
    results = []
    for ind in template["indicators"]:
        data = apply_where(records, ind.get("where"))
        display, chart = BUILDERS[ind["type"]](data, ind, fields)
        results.append({"id": ind["id"], "label": ind["label"], "type": ind["type"],
                        "note": ind.get("note", ""), "display": display, "chart": chart})
    return results


def report_to_csv(results):
    """One long CSV of the SUPPRESSED display tables: indicator, row, column, value."""
    rows = []
    for r in results:
        for row_name, row in r["display"].iterrows():
            for col_name, value in row.items():
                rows.append({"indicator_id": r["id"], "indicator": r["label"],
                             "row": row_name, "column": col_name, "value": value})
    return pd.DataFrame(rows).to_csv(index=False)
