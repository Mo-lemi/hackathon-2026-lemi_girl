"""Shared setup for every page: page config, safety banner, config + data loading."""
import streamlit as st

from core import storage
from core.anonymise import get_secret_key
from core.reports import add_periods, field_lookup, load_intake_config, load_templates

APP_NAME = "GBV Reporting Pipeline (demo)"


def setup(page_title):
    """Call first on every page. Returns a dict with config, templates, key and records."""
    st.set_page_config(page_title=f"{page_title} · {APP_NAME}", layout="wide")

    cfg = load_intake_config()
    key, is_demo_key = get_secret_key()
    storage.init_db(cfg, key)  # cheap: only fills mock data when the table is empty
    records = add_periods(storage.load_records(), cfg.get("financial_year_start_month", 4))

    st.caption("All data in this app is synthetic (mock) data. No real survivor information.")
    if is_demo_key:
        st.warning("Running with the DEMO key for Client File Numbers. "
                   "Set CFN_SECRET_KEY in .streamlit/secrets.toml for real use.", icon="🔑")

    return {"cfg": cfg, "fields": field_lookup(cfg), "templates": load_templates(),
            "key": key, "records": records}


def period_filter(records, label="Reporting period", key=None):
    """Select box for a DSD quarter (or all). Returns (filtered records, period label)."""
    quarters = sorted(records["quarter"].unique(), reverse=True)
    choice = st.selectbox(label, ["All periods"] + quarters, key=key)
    if choice == "All periods":
        return records, choice
    return records[records["quarter"] == choice], choice
