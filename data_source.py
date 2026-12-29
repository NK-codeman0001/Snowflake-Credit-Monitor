import streamlit as st
from snowflake.snowpark.context import get_active_session

@st.cache_resource
def get_session():
    return get_active_session()

@st.cache_data(ttl=3600)
def run_query(sql: str):
    """Executes a SQL query using your active SSO session and caches results for 1 hour."""
    session = get_session()
    return session.sql(sql).to_pandas()