"""Synthetic (fake) intake records for the demo. NO real data.

The generator reads the field list from config/intake_fields.toml, so it keeps working if
fields change. Fields it knows get realistic-looking weights; unknown fields get random options.
A fixed seed means the same data every run, so the demo is predictable.
"""
import random
from datetime import date, timedelta

import pandas as pd

from core.anonymise import make_cfn

# Relative weights per option (bigger = more common). Missing options get weight 1.
WEIGHTS = {
    "age_band": {"0-17": 8, "18-24": 22, "25-34": 32, "35-49": 25, "50+": 10, "Unknown": 3},
    "sex": {"Female": 85, "Male": 12, "Other / prefer not to say": 3},
    "disability": {"Yes": 8, "No": 88, "Unknown": 4},
    "violence_type": {"Physical": 40, "Sexual": 20, "Emotional / psychological": 25,
                      "Economic": 10, "Other": 5},
    "referred_to": {"None": 45, "SAPS": 18, "Clinic / hospital": 12,
                    "Thuthuzela Care Centre": 8, "Court": 10, "Other NGO": 7},
    "safety_plan": {"Yes": 62, "No": 38},
}

# Chance that a client gets each service (multiselect fields).
SERVICE_RATES = {"Counselling": 0.8, "Shelter": 0.2, "Court support": 0.15,
                 "Legal advice": 0.2, "Medical support": 0.15, "Economic empowerment": 0.1}

# Share of records per org. The last org is small on purpose, so suppression shows up.
ORG_SHARES = [0.40, 0.30, 0.22, 0.08]


def _pick(rng, field):
    weights_for = WEIGHTS.get(field["name"], {})
    weights = [weights_for.get(option, 1) for option in field["options"]]
    return rng.choices(field["options"], weights=weights)[0]


def _pick_many(rng, field):
    chosen = [o for o in field["options"] if rng.random() < SERVICE_RATES.get(o, 0.15)]
    return chosen or [field["options"][0]]  # everyone gets at least one service


def _number(rng, name, record):
    in_shelter = "Shelter" in record.get("services", "").split(";")
    if name == "hours_to_first_service":
        bucket = rng.random()
        if bucket < 0.7:
            return rng.randint(0, 24)
        if bucket < 0.9:
            return rng.randint(25, 72)
        return rng.randint(73, 168)
    if name == "shelter_nights":
        return rng.randint(1, 90) if in_shelter else 0
    if name == "children_accompanying":
        return rng.choices([0, 1, 2, 3], weights=[50, 25, 15, 10])[0] if in_shelter else 0
    return 0


def generate_records(intake_cfg, key, n=400, seed=42,
                     start=date(2026, 1, 1), end=date(2026, 11, 30), orgs=None):
    """Return a DataFrame of n fake intake records, spread over `orgs`
    (default: the background network organisations from the config)."""
    rng = random.Random(seed)
    orgs = orgs or intake_cfg["network_orgs"]
    shares = (ORG_SHARES + [0.2] * len(orgs))[: len(orgs)]
    days = (end - start).days

    rows = []
    for i in range(n):
        org = rng.choices(orgs, weights=shares)[0]
        record = {
            # Fake register number -> CFN. The register number itself is not kept.
            "cfn": make_cfn(org, f"REG-{i:05d}", key),
            "org": org,
            "intake_date": (start + timedelta(days=rng.randint(0, days))).isoformat(),
        }
        # Selects first, so number fields can depend on them (e.g. shelter nights).
        for field in intake_cfg["fields"]:
            if field["type"] == "select":
                record[field["name"]] = _pick(rng, field)
            elif field["type"] == "multiselect":
                record[field["name"]] = ";".join(_pick_many(rng, field))
        for field in intake_cfg["fields"]:
            if field["type"] == "number":
                record[field["name"]] = _number(rng, field["name"], record)
        rows.append(record)

    return pd.DataFrame(rows).sort_values("intake_date", ignore_index=True)
