import streamlit as st

st.set_page_config(page_title="Asset Exposure Discovery", page_icon="app/assets/icon.svg", layout="wide")

with st.sidebar:
    st.caption("Synthetic data. Illustrative logic, not production, security, or compliance advice. "
               "Not an official Snowflake product.")

st.navigation([
    st.Page("app_pages/overview.py", title="Exposure overview", icon=":material/radar:", default=True),
    st.Page("app_pages/queue.py", title="Gap queue", icon=":material/format_list_bulleted:"),
    st.Page("app_pages/detail.py", title="Asset detail", icon=":material/travel_explore:"),
]).run()
