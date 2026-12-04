"""Entry point and sidebar menu. Run with: python -m streamlit run app.py

st.navigation lets us name each page in the sidebar (so the first item says "Home",
not the file name "app"). The page files themselves stay as they are.
"""
import streamlit as st

pages = [
    st.Page("home.py", title="Home", icon=":material/home:", default=True),
    st.Page("pages/1_Intake.py", title="Intake", icon=":material/edit_note:", url_path="intake"),
    st.Page("pages/2_Reports.py", title="Reports", icon=":material/description:",
            url_path="reports"),
    st.Page("pages/3_Sector_Dashboard.py", title="Sector Dashboard",
            icon=":material/insights:", url_path="sector-dashboard"),
]
st.navigation(pages).run()
