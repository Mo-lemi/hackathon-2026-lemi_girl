"""Shared setup for every page: page config, back-to-Home link, config + data loading."""
import streamlit as st

from core import auth, storage
from core.anonymise import get_secret_key
from core.reports import add_periods, field_lookup, load_intake_config, load_templates

APP_NAME = "Khepcha"
TAGLINE = "Khepcha it once."


def setup(page_title, home_link=True):
    """Call first on every page. Returns a dict with config, templates, key, records and the
    signed-in organisation (`org`, None on the sign-in page)."""
    st.set_page_config(page_title=f"{page_title} · {APP_NAME}", layout="wide")

    cfg = load_intake_config()
    key, is_demo_key = get_secret_key()
    storage.init_db(cfg, key)  # cheap: only fills mock data when the table is empty
    auth.ensure_sample_orgs(cfg)  # Org A-D can sign in with the demo password
    records = add_periods(storage.load_records(), cfg.get("financial_year_start_month", 4))

    # Every page except Home gets a link back to Home at the top.
    # The demo-key notice is shown on the Home page only (see home.py), not on every page.
    if home_link and page_title != "Home":
        st.page_link("home.py", label="Home", icon=":material/arrow_back:")

    return {"cfg": cfg, "fields": field_lookup(cfg), "templates": load_templates(),
            "key": key, "is_demo_key": is_demo_key, "records": records,
            "org": auth.signed_in_org()}


def period_filter(records, label="Reporting period", key=None, placeholder=None):
    """Select box for a DSD quarter (or all). Returns (filtered records, period label).

    With a placeholder the box starts empty (latest quarter listed first, "All periods" last)
    and returns (None, None) until something is picked.
    """
    quarters = sorted(records["quarter"].unique(), reverse=True)
    if placeholder:
        choice = st.selectbox(label, quarters + ["All periods"], index=None,
                              placeholder=placeholder, key=key)
        if choice is None:
            return None, None
    else:
        choice = st.selectbox(label, ["All periods"] + quarters, key=key)
    if choice == "All periods":
        return records, choice
    return records[records["quarter"] == choice], choice
