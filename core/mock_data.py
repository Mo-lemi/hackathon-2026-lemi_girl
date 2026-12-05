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
    "referred_to": {"None": 45, "SAPS": 18, "Clinic / hospital": 12,
                    "Thuthuzela Care Centre": 8, "Court": 10, "Other NGO": 7},
    "safety_plan": {"Yes": 62, "No": 38},
}

# Multiselect fields: the chance that each option is ticked, independently.
RATES = {
    # Chance that a client gets each service.
    "services": {"Counselling": 0.8, "Shelter": 0.2, "Court support": 0.15,
                 "Legal advice": 0.2, "Medical support": 0.15, "Economic empowerment": 0.1},
    # Chance that a client experienced each form of abuse. POWA: abused women usually
    # experience multiple forms, so most clients end up with two or more.
    "violence_type": {"Physical": 0.6, "Sexual": 0.3, "Emotional / psychological": 0.75,
                      "Financial": 0.4, "Other": 0.05},
}

# Bump this whenever the way mock data is generated changes: the local database then rebuilds
# itself with the new mock data (see storage.init_db).
MOCK_VERSION = 4

# Each sample organisation has a profile, so its reports tell a believable story and the
# Sector Dashboard shows real differences. Anything not set here uses the defaults above.
#   share          = share of the 400 sample records (Org D is small on purpose: lots of "<5")
#   weights        = overrides for WEIGHTS (bigger = more common)
#   rates          = overrides for RATES, per multiselect field
#   shelter_nights = (min, max) nights for clients in shelter
PROFILES = {
    "Org A": {
        "label": "counselling centre", "share": 0.40,
        "rates": {"services": {"Counselling": 0.97, "Shelter": 0.05},
                  "violence_type": {"Emotional / psychological": 0.9, "Physical": 0.45,
                                    "Sexual": 0.2}},
    },
    "Org B": {
        "label": "shelter", "share": 0.30,
        "weights": {"safety_plan": {"Yes": 85, "No": 15}},
        "rates": {"services": {"Shelter": 0.75, "Counselling": 0.7},
                  "violence_type": {"Physical": 0.85, "Emotional / psychological": 0.7,
                                    "Financial": 0.55}},
        "shelter_nights": (14, 90),
    },
    "Org C": {
        "label": "legal and court support", "share": 0.22,
        "weights": {"referred_to": {"None": 15, "SAPS": 35, "Court": 30,
                                    "Clinic / hospital": 8, "Thuthuzela Care Centre": 7}},
        "rates": {"services": {"Court support": 0.7, "Legal advice": 0.75, "Counselling": 0.45,
                               "Shelter": 0.05}},
    },
    "Org D": {
        "label": "small youth outreach project", "share": 0.08,
        "weights": {"age_band": {"0-17": 25, "18-24": 55, "25-34": 12, "35-49": 3, "50+": 1}},
        "rates": {"services": {"Counselling": 0.9, "Shelter": 0.05},
                  "violence_type": {"Sexual": 0.8, "Physical": 0.35,
                                    "Emotional / psychological": 0.5, "Financial": 0.1}},
    },
}


def profile_label(org):
    """Short description of a sample organisation, e.g. "shelter" (None for other orgs)."""
    return PROFILES.get(org, {}).get("label")


def _pick(rng, field, profile):
    weights_for = {**WEIGHTS.get(field["name"], {}),
                   **profile.get("weights", {}).get(field["name"], {})}
    weights = [weights_for.get(option, 1) for option in field["options"]]
    return rng.choices(field["options"], weights=weights)[0]


def _pick_many(rng, field, profile):
    name = field["name"]
    rates = {**RATES.get(name, {}), **profile.get("rates", {}).get(name, {})}
    chosen = [o for o in field["options"] if rng.random() < rates.get(o, 0.15)]
    # Everyone gets at least one (one service, one form of abuse): the most likely option.
    return chosen or [max(field["options"], key=lambda o: rates.get(o, 0.15))]


def _wait(rng, progress):
    """How long the client waited for a first service. `progress` runs from 0 (first day of the
    sample) to 1 (last day). Built-in trend: the share seen within 48 hours (same day or 1-2 days)
    climbs from about 55% to about 90% (the story: less time on paperwork, more for clients)."""
    if rng.random() < 0.45 + 0.50 * progress:
        return rng.choices(["Same day", "1-2 days"], weights=[40, 60])[0]
    return rng.choices(["3-7 days", "More than a week"], weights=[70, 30])[0]


def _number(rng, name, record, profile):
    in_shelter = "Shelter" in record.get("services", "").split(";")
    if name == "shelter_nights":
        low, high = profile.get("shelter_nights", (1, 30))
        return rng.randint(low, high) if in_shelter else 0
    if name == "children_accompanying":
        return rng.choices([0, 1, 2, 3], weights=[50, 25, 15, 10])[0] if in_shelter else 0
    return 0


def generate_records(intake_cfg, key, n=400, seed=42,
                     start=date(2026, 1, 1), end=date(2026, 11, 30), orgs=None):
    """Return a DataFrame of n fake intake records, spread over `orgs`
    (default: the background network organisations from the config)."""
    rng = random.Random(seed)
    orgs = orgs or intake_cfg["network_orgs"]
    shares = [PROFILES.get(org, {}).get("share", 0.2) for org in orgs]
    days = (end - start).days

    rows = []
    for i in range(n):
        org = rng.choices(orgs, weights=shares)[0]
        profile = PROFILES.get(org, {})
        day = rng.randint(0, days)
        record = {
            # Fake register number -> CFN. The register number itself is not kept.
            "cfn": make_cfn(org, f"REG-{i:05d}", key),
            "org": org,
            "intake_date": (start + timedelta(days=day)).isoformat(),
        }
        # Selects first, so number fields can depend on them (e.g. shelter nights).
        for field in intake_cfg["fields"]:
            if field["name"] == "wait_for_first_service":
                record[field["name"]] = _wait(rng, day / days)
            elif field["type"] == "select":
                record[field["name"]] = _pick(rng, field, profile)
            elif field["type"] == "multiselect":
                record[field["name"]] = ";".join(_pick_many(rng, field, profile))
        for field in intake_cfg["fields"]:
            if field["type"] == "number":
                record[field["name"]] = _number(rng, field["name"], record, profile)
        rows.append(record)

    return pd.DataFrame(rows).sort_values("intake_date", ignore_index=True)
