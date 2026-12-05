"""Anonymisation helpers.

1. Client File Numbers (CFN): a keyed hash of the organisation's own register number.
   - Same input + same key -> same CFN every time, so records can be linked.
   - Without the secret key nobody can work backwards from a CFN to the register number,
     and nobody can test guesses either (unlike a plain hash).
   - The raw register number is never stored.

2. Small-number suppression: any count from 1 to 4 is shown as "<5", so a small group
   (e.g. "2 clients aged 50+ with a disability in Zola") can't point to a real person.
"""
import base64
import hashlib
import hmac

import pandas as pd

THRESHOLD = 5
DEMO_KEY = "demo-key-NOT-SECRET-set-CFN_SECRET_KEY-in-secrets"


def get_secret_key():
    """Return (key, is_demo). Reads CFN_SECRET_KEY from Streamlit secrets if it is set."""
    try:
        import streamlit as st

        key = st.secrets.get("CFN_SECRET_KEY")
    except Exception:  # no secrets file, or not running inside Streamlit
        key = None
    if key:
        return key, False
    return DEMO_KEY, True


def make_cfn(org, register_number, key):
    """Turn an org's register number into an anonymised Client File Number like CFN-7Q2K9X.

    The org name is part of the input, so the same register number at two orgs gives two CFNs.
    Spaces and letter case are ignored, so " reg-12 " and "REG-12" give the same CFN.
    """
    message = f"{org}|{str(register_number).strip().upper()}"
    digest = hmac.new(key.encode(), message.encode(), hashlib.sha256).digest()
    # Base32 uses only A-Z and 2-7: easy to read out loud and to type.
    return "CFN-" + base64.b32encode(digest).decode()[:6]


def suppression_mask(counts, threshold=THRESHOLD):
    """Return a True/False table: True means "hide this cell".

    `counts` is a table of counts, optionally with a "Total" row and/or "Total" column.

    Step 1 (primary): hide every count from 1 to threshold-1. Zeros are safe to show.
    Step 2 (secondary): if a row or column has a Total and exactly ONE hidden cell, the hidden
    value could be worked out as Total minus the others. So also hide the next smallest cell
    in that line. Repeat until nothing changes.
    """
    c = counts.fillna(0)
    mask = (c > 0) & (c < threshold)

    inner_rows = [r for r in c.index if r != "Total"]
    inner_cols = [k for k in c.columns if k != "Total"]

    lines = []
    if "Total" in c.columns:  # each row adds up to its Total cell
        lines += [[(r, k) for k in inner_cols] for r in c.index]
    if "Total" in c.index:  # each column adds up to its Total cell
        lines += [[(r, k) for r in inner_rows] for k in c.columns]

    changed = True
    while changed:
        changed = False
        for line in lines:
            hidden = [cell for cell in line if mask.at[cell]]
            if len(hidden) != 1:
                continue
            candidates = [cell for cell in line if not mask.at[cell] and c.at[cell] > 0]
            if candidates:
                smallest = min(candidates, key=lambda cell: c.at[cell])
                mask.at[smallest] = True
                changed = True
    return mask


def is_small(counts, threshold=THRESHOLD):
    """True where a count is 1 to threshold-1 (the cells that really are "<5")."""
    return (counts > 0) & (counts < threshold)


def to_display(values, mask, small=None, fmt="{:,.0f}"):
    """Turn a numeric table into text, replacing hidden cells with a label.

    Two labels, so the table never says something untrue:
      "<5"     -> the value really is 1-4 (`small` is True)
      "hidden" -> the value may be bigger; it is hidden only so a "<5" cell can't be
                  worked out from the total (secondary suppression), or because it is a
                  sum from fewer than 5 clients.
    """
    out = values.copy().astype(object)
    for r in values.index:
        for k in values.columns:
            v = values.at[r, k]
            if mask.at[r, k]:
                out.at[r, k] = "<5" if small is not None and small.at[r, k] else "hidden"
            elif pd.isna(v):
                out.at[r, k] = ""
            else:
                out.at[r, k] = fmt.format(v)
    return out


def suppress(counts, threshold=THRESHOLD):
    """Shortcut: a count table -> a display table with small numbers shown as "<5"."""
    return to_display(counts, suppression_mask(counts, threshold), is_small(counts, threshold))
