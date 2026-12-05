"""Find a case: look up one client's intake records by register number or CFN.

Safety rules:
- Only the signed-in organisation's records are searched (the CFN includes the org name, and
  the records are filtered by org as well).
- Exact match only: a register number is turned into its CFN, the same way Intake does it.
  There is no partial search, so typing "2026" can't list every client.
- The register number is never stored or shown back; only the CFN is.
"""
import re

import pandas as pd

from core.anonymise import make_cfn

CFN_PATTERN = re.compile(r"^CFN-[A-Z2-7]{6}$")


def to_cfn(query, org, key):
    """What the user typed -> the CFN to look for. A CFN is used as-is (any letter case);
    anything else is treated as the org's register number. Returns None for an empty box."""
    query = query.strip()
    if not query:
        return None
    if CFN_PATTERN.match(query.upper()):
        return query.upper()
    return make_cfn(org, query, key)


def find_cases(records, org, query, key):
    """This organisation's intake records for one client, oldest first."""
    cfn = to_cfn(query, org, key)
    if cfn is None:
        return records.iloc[0:0]
    found = records[(records["org"] == org) & (records["cfn"] == cfn)]
    return found.sort_values("intake_date")


def case_table(found, intake_cfg):
    """One column per intake (headed by its date), one row per question, in form order.
    Tick-all-that-apply answers are shown as "Physical, Sexual"."""
    columns = {}
    for n, (_, record) in enumerate(found.iterrows(), start=1):
        answers = {}
        for field in intake_cfg["fields"]:
            value = record.get(field["name"])
            if field["type"] == "multiselect":
                value = ", ".join(v for v in str(value or "").split(";") if v) or "None"
            elif pd.isna(value):
                value = ""
            answers[field["label"]] = str(value)
        heading = f"Intake {n}: {record['intake_date']}" if len(found) > 1 else record["intake_date"]
        columns[heading] = answers
    return pd.DataFrame(columns)
