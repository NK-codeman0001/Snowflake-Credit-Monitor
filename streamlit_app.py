"""
Snowflake Credit Monitor - Self-Contained Streamlit in Snowflake App
"""

from datetime import datetime
import pandas as pd
import plotly.express as px
import streamlit as st

# ==============================================================================
# CONFIGURATION
# ==============================================================================
CACHE_TTL = 300  # 5 minutes
CREDIT_RATE = 3.0  # USD per credit (adjust to your contract rate)
DEFAULT_WAREHOUSE = "COMPUTE_WH"

WAREHOUSE_SIZE_MULTIPLIERS = {
    "X-Small": 1,
    "Small": 2,
    "Medium": 4,
    "Large": 8,
    "X-Large": 16,
    "2X-Large": 32,
    "3X-Large": 64,
    "4X-Large": 128,
}

st.set_page_config(
    page_title="Snowflake Credit Monitor",
    page_icon="❄️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ==============================================================================
# SNOWFLAKE CONNECTION (SSO / Native Snowsight Session)
# ==============================================================================
def get_cursor():
    """Returns a Snowflake cursor using the active Snowsight session."""
    try:
        conn = st.connection("snowflake")
        return conn.cursor()
    except Exception as e:
        st.error(f"Snowflake connection failed: {e}")
        return None


def _format_wh_list(warehouses: tuple) -> str:
    return "', '".join(w.replace("'", "''") for w in warehouses)


# ==============================================================================
# CACHED QUERIES
# ==============================================================================
@st.cache_data(ttl=60)
def get_warehouse_list() -> list:
    cur = get_cursor()
    if not cur:
        return [DEFAULT_WAREHOUSE]
    try:
        cur.execute("SHOW WAREHOUSES")
        warehouses = [row[0] for row in cur.fetchall()]
        return warehouses if warehouses else [DEFAULT_WAREHOUSE]
    except Exception:
        return [DEFAULT_WAREHOUSE]


@st.cache_data(ttl=CACHE_TTL)
def get_total_credits(days_back: int, warehouses: tuple) -> dict:
    cur = get_cursor()
    if not cur or not warehouses:
        return {"credits": 0.0, "cost": 0.0, "queries": 0}

    wh_list = _format_wh_list(warehouses)
    try:
        cur.execute(f"""
            SELECT ROUND(SUM(credits_used), 4)
            FROM SNOWFLAKE.ACCOUNT_USAGE.WAREHOUSE_METERING_HISTORY
            WHERE warehouse_name IN ('{wh_list}')
              AND start_time >= DATEADD('day', -{days_back}, CURRENT_TIMESTAMP())
        """)
        res = cur.fetchone()
        credits = float(res[0]) if res and res[0] is not None else 0.0

        cur.execute(f"""
            SELECT COUNT(*)
            FROM SNOWFLAKE.ACCOUNT_USAGE.QUERY_HISTORY
            WHERE warehouse_name IN ('{wh_list}')
              AND start_time >= DATEADD('day', -{days_back}, CURRENT_TIMESTAMP())
        """)
        q_res = cur.fetchone()
        queries = int(q_res[0]) if q_res and q_res[0] is not None else 0

        return {"credits": credits, "cost": credits * CREDIT_RATE, "queries": queries}
    except Exception as e:
        st.error(f"Total credits query failed: {e}")
        return {"credits": 0.0, "cost": 0.0, "queries": 0}


@st.cache_data(ttl=CACHE_TTL)
def get_per_warehouse_credits(days_back: int, warehouses: tuple) -> pd.DataFrame:
    cur = get_cursor()
    if not cur or not warehouses:
        return pd.DataFrame()

    wh_list = _format_wh_list(warehouses)
    query = f"""
        SELECT
            warehouse_name,
            ROUND(SUM(credits_used), 4) AS total_credits,
            ROUND(SUM(credits_used_compute), 4) AS compute_credits,
            ROUND(SUM(credits_used_cloud_services), 4) AS cloud_credits,
            COUNT(*) AS metering_events
        FROM SNOWFLAKE.ACCOUNT_USAGE.WAREHOUSE_METERING_HISTORY
        WHERE warehouse_name IN ('{wh_list}')
          AND start_time >= DATEADD('day', -{days_back}, CURRENT_TIMESTAMP())
        GROUP BY 1
        ORDER BY 2 DESC
    """
    try:
        cur.execute(query)
        df = pd.DataFrame(
            cur.fetchall(),
            columns=["Warehouse", "Total Credits", "Compute Credits", "Cloud Credits", "Events"],
        )
        for col in ["Total Credits", "Compute Credits", "Cloud Credits"]:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)
        return df
    except Exception as e:
        st.error(f"Per-warehouse query failed: {e}")
        return pd.DataFrame()


@st.cache_data(ttl=CACHE_TTL)
def get_daily_credits(days_back: int, warehouses: tuple) -> pd.DataFrame:
    cur = get_cursor()
    if not cur or not warehouses:
        return pd.DataFrame()

    wh_list = _format_wh_list(warehouses)
    query = f"""
        SELECT
            DATE_TRUNC('day', start_time)::date AS load_date,
            warehouse_name,
            ROUND(SUM(credits_used), 4) AS total_credits,
            ROUND(SUM(credits_used_compute), 4) AS compute_credits,
            ROUND(SUM(credits_used_cloud_services), 4) AS cloud_credits,
            COUNT(*) AS metering_events
        FROM SNOWFLAKE.ACCOUNT_USAGE.WAREHOUSE_METERING_HISTORY
        WHERE warehouse_name IN ('{wh_list}')
          AND start_time >= DATEADD('day', -{days_back}, CURRENT_TIMESTAMP())
        GROUP BY 1, 2
        ORDER BY 1 DESC
    """
    try:
        cur.execute(query)
        df = pd.DataFrame(
            cur.fetchall(),
            columns=["Date", "Warehouse", "Total Credits", "Compute Credits", "Cloud Credits", "Events"],
        )
        for col in ["Total Credits", "Compute Credits", "Cloud Credits"]:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)
        return df
    except Exception as e:
        st.error(f"Daily credits query failed: {e}")
        return pd.DataFrame()


@st.cache_data(ttl=CACHE_TTL)
def get_hourly_breakdown(days_back: int, warehouses: tuple) -> pd.DataFrame:
    cur = get_cursor()
    if not cur or not warehouses:
        return pd.DataFrame()

    wh_list = _format_wh_list(warehouses)
    query = f"""
        SELECT
            DATE_TRUNC('hour', start_time) AS load_hour,
            ROUND(SUM(credits_used), 4) AS credits,
            COUNT(*) AS operations
        FROM SNOWFLAKE.ACCOUNT_USAGE.WAREHOUSE_METERING_HISTORY
        WHERE warehouse_name IN ('{wh_list}')
          AND start_time >= DATEADD('day', -{days_back}, CURRENT_TIMESTAMP())
        GROUP BY 1
        ORDER BY 1 DESC
    """
    try:
        cur.execute(query)
        df = pd.DataFrame(cur.fetchall(), columns=["Hour", "Credits", "Operations"])
        df["Credits"] = pd.to_numeric(df["Credits"], errors="coerce").fillna(0.0)
        return df
    except Exception as e:
        st.error(f"Hourly breakdown query failed: {e}")
        return pd.DataFrame()


@st.cache_data(ttl=CACHE_TTL)
def get_query_breakdown(days_back: int, warehouses: tuple) -> pd.DataFrame:
    cur = get_cursor()
    if not cur or not warehouses:
        return pd.DataFrame()

    wh_list = _format_wh_list(warehouses)
    query = f"""
        SELECT
            query_type,
            COUNT(*) AS query_count,
            ROUND(SUM(total_elapsed_time)/1000, 2) AS total_seconds,
            ROUND(SUM(bytes_scanned)/1e9, 2) AS gb_scanned,
            SUM(rows_produced) AS rows_produced
        FROM SNOWFLAKE.ACCOUNT_USAGE.QUERY_HISTORY
        WHERE warehouse_name IN ('{wh_list}')
          AND start_time >= DATEADD('day', -{days_back}, CURRENT_TIMESTAMP())
          AND query_type IN ('INSERT', 'COPY', 'MERGE', 'CREATE_TABLE_AS_SELECT', 'SELECT')
        GROUP BY 1
        ORDER BY 2 DESC
    """
    try:
        cur.execute(query)
        df = pd.DataFrame(
            cur.fetchall(),
            columns=["Query Type", "Count", "Total Seconds", "GB Scanned", "Rows Produced"],
        )
        for col in ["Total Seconds", "GB Scanned"]:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)
        return df
    except Exception as e:
        st.error(f"Query breakdown failed: {e}")
        return pd.DataFrame()


@st.cache_data(ttl=CACHE_TTL)
def get_warehouse_efficiency(days_back: int, warehouses: tuple) -> pd.DataFrame:
    cur = get_cursor()
    if not cur or not warehouses:
        return pd.DataFrame()

    wh_list = _format_wh_list(warehouses)
    query = f"""
        WITH load_stats AS (
            SELECT
                warehouse_name,
                AVG(avg_running) AS avg_running_queries,
                AVG(avg_queued_load) AS avg_queue_load
            FROM SNOWFLAKE.ACCOUNT_USAGE.WAREHOUSE_LOAD_HISTORY
            WHERE warehouse_name IN ('{wh_list}')
              AND start_time >= DATEADD('day', -{days_back}, CURRENT_TIMESTAMP())
            GROUP BY 1
        ),
        metering_stats AS (
            SELECT
                warehouse_name,
                SUM(credits_used) AS total_credits,
                COUNT(DISTINCT DATE_TRUNC('hour', start_time)) AS active_hours
            FROM SNOWFLAKE.ACCOUNT_USAGE.WAREHOUSE_METERING_HISTORY
            WHERE warehouse_name IN ('{wh_list}')
              AND start_time >= DATEADD('day', -{days_back}, CURRENT_TIMESTAMP())
            GROUP BY 1
        ),
        query_stats AS (
            SELECT
                warehouse_name,
                COUNT(*) AS total_queries,
                AVG(queued_overload_time)/1000 AS avg_queue_time_sec,
                AVG(execution_time)/1000 AS avg_exec_time_sec
            FROM SNOWFLAKE.ACCOUNT_USAGE.QUERY_HISTORY
            WHERE warehouse_name IN ('{wh_list}')
              AND start_time >= DATEADD('day', -{days_back}, CURRENT_TIMESTAMP())
            GROUP BY 1
        )
        SELECT
            COALESCE(l.warehouse_name, m.warehouse_name, q.warehouse_name) AS warehouse_name,
            COALESCE(l.avg_running_queries, 0),
            COALESCE(l.avg_queue_load, 0),
            COALESCE(m.total_credits, 0),
            COALESCE(m.active_hours, 0),
            COALESCE(q.total_queries, 0),
            COALESCE(q.avg_queue_time_sec, 0),
            COALESCE(q.avg_exec_time_sec, 0)
        FROM load_stats l
        FULL OUTER JOIN metering_stats m ON l.warehouse_name = m.warehouse_name
        FULL OUTER JOIN query_stats q ON COALESCE(l.warehouse_name, m.warehouse_name) = q.warehouse_name
        ORDER BY 4 DESC
    """
    try:
        cur.execute(query)
        df = pd.DataFrame(
            cur.fetchall(),
            columns=[
                "Warehouse", "Avg Running Queries", "Avg Queue Load", "Total Credits",
                "Active Hours", "Total Queries", "Avg Queue Time (s)", "Avg Exec Time (s)",
            ],
        )
        for col in df.columns:
            if col != "Warehouse":
                df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0).round(3)
        return df
    except Exception as e:
        st.error(f"Efficiency query failed: {e}")
        return pd.DataFrame()


@st.cache_data(ttl=CACHE_TTL)
def get_expensive_queries(days_back: int, warehouses: tuple, limit: int = 10) -> pd.DataFrame:
    cur = get_cursor()
    if not cur or not warehouses:
        return pd.DataFrame()

    wh_list = _format_wh_list(warehouses)
    query = f"""
        SELECT
            query_id,
            user_name,
            warehouse_name,
            warehouse_size,
            query_type,
            ROUND(execution_time/1000, 2) AS exec_seconds,
            ROUND(total_elapsed_time/1000, 2) AS total_seconds,
            ROUND(bytes_scanned/1e9, 3) AS gb_scanned,
            rows_produced,
            ROUND(credits_used_cloud_services, 6) AS cloud_credits,
            start_time,
            SUBSTR(query_text, 1, 150) AS query_preview
        FROM SNOWFLAKE.ACCOUNT_USAGE.QUERY_HISTORY
        WHERE warehouse_name IN ('{wh_list}')
          AND start_time >= DATEADD('day', -{days_back}, CURRENT_TIMESTAMP())
          AND execution_time > 0
        ORDER BY execution_time DESC
        LIMIT {limit}
    """
    try:
        cur.execute(query)
        df = pd.DataFrame(
            cur.fetchall(),
            columns=[
                "Query ID", "User", "Warehouse", "Size", "Type", "Exec (s)",
                "Total (s)", "GB Scanned", "Rows", "Cloud Credits", "Start Time", "Query Preview",
            ],
        )
        for col in ["Exec (s)", "Total (s)", "GB Scanned", "Cloud Credits"]:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)

        df["Est. Credits"] = df.apply(
            lambda r: round((r["Exec (s)"] / 3600) * WAREHOUSE_SIZE_MULTIPLIERS.get(r["Size"], 1), 6),
            axis=1,
        )
        df["Est. Cost ($)"] = (df["Est. Credits"] * CREDIT_RATE).round(4)
        return df
    except Exception as e:
        st.error(f"Expensive queries failed: {e}")
        return pd.DataFrame()


# ==============================================================================
# MAIN APP
# ==============================================================================
def main():
    st.title("❄️ Snowflake Credit Monitor")
    st.markdown("*Credit consumption, warehouse efficiency, and query performance*")

    # Sidebar controls
    with st.sidebar:
        st.header("Filters")
        available_warehouses = get_warehouse_list()
        selected_warehouses = st.multiselect(
            "Select Warehouses",
            options=available_warehouses,
            default=available_warehouses[:3],
        )
        days_back = st.slider("Lookback Period (Days)", min_value=1, max_value=90, value=7)
        if st.button("Refresh Data"):
            st.cache_data.clear()
            st.rerun()

    if not selected_warehouses:
        st.info("Select at least one warehouse from the sidebar to view metrics.")
        return

    warehouses_tuple = tuple(selected_warehouses)

    # 1. Summary Metrics
    summary = get_total_credits(days_back, warehouses_tuple)
    m1, m2, m3 = st.columns(3)
    m1.metric("Total Credits", f"{summary['credits']:,.2f}")
    m2.metric("Estimated Cost", f"${summary['cost']:,.2f}")
    m3.metric("Total Queries", f"{summary['queries']:,}")

    st.markdown("---")

    # 2. Per-Warehouse Breakdown
    if len(selected_warehouses) > 1:
        st.subheader("🏢 Credits by Warehouse")
        wh_df = get_per_warehouse_credits(days_back, warehouses_tuple)
        if not wh_df.empty:
            fig_wh = px.bar(wh_df, x="Warehouse", y="Total Credits", text_auto=".2f")
            st.plotly_chart(fig_wh, use_container_width=True)
        st.markdown("---")

    # 3. Daily & Hourly Charts
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("📈 Daily Credits")
        daily_df = get_daily_credits(days_back, warehouses_tuple)
        if not daily_df.empty:
            fig_daily = px.bar(daily_df, x="Date", y="Total Credits", color="Warehouse")
            st.plotly_chart(fig_daily, use_container_width=True)
        else:
            st.info("No daily credit data found.")

    with col2:
        st.subheader("⏱️ Hourly Credits")
        hourly_df = get_hourly_breakdown(days_back, warehouses_tuple)
        if not hourly_df.empty:
            fig_hourly = px.line(hourly_df, x="Hour", y="Credits")
            st.plotly_chart(fig_hourly, use_container_width=True)
        else:
            st.info("No hourly credit data found.")

    st.markdown("---")

    # 4. Query Breakdown
    st.subheader("🔍 Query Type Breakdown")
    q_df = get_query_breakdown(days_back, warehouses_tuple)
    if not q_df.empty:
        st.dataframe(q_df, use_container_width=True, hide_index=True)
    else:
        st.info("No query history found for the selected period.")

    st.markdown("---")

    # 5. Warehouse Efficiency
    st.subheader("⚡ Warehouse Efficiency")
    eff_df = get_warehouse_efficiency(days_back, warehouses_tuple)
    if not eff_df.empty:
        st.dataframe(eff_df, use_container_width=True, hide_index=True)
    else:
        st.info("No efficiency metrics available.")

    st.markdown("---")

    # 6. Expensive Queries (Lazy Loaded)
    st.subheader("💸 Top Expensive Queries")
    if st.checkbox("Load Top 10 Longest-Running Queries", value=False):
        exp_df = get_expensive_queries(days_back, warehouses_tuple, limit=10)
        if not exp_df.empty:
            st.dataframe(exp_df, use_container_width=True, hide_index=True)
        else:
            st.info("No expensive queries found.")

    st.markdown("---")

    # 7. Daily Breakdown Table
    st.subheader("📅 Daily Breakdown")
    if not daily_df.empty:
        display_df = daily_df.copy()
        display_df["Cost ($)"] = display_df["Total Credits"].apply(lambda x: f"${x * CREDIT_RATE:.2f}")
        st.dataframe(
            display_df[["Date", "Warehouse", "Total Credits", "Compute Credits", "Cloud Credits", "Cost ($)", "Events"]],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No daily data available.")

    st.markdown("---")
    st.caption(
        f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | "
        f"Warehouses: {', '.join(selected_warehouses)} | Period: Last {days_back} days"
    )


if __name__ == "__main__":
    main()