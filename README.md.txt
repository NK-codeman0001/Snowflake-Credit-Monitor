# ❄️ Snowflake Credit & Performance Monitor

[![Streamlit in Snowflake](https://img.shields.io/badge/Streamlit_in_Snowflake-Container_Runtime-29B5E8?logo=snowflake&logoColor=white)](https://docs.snowflake.com/en/developer-guide/streamlit/about-streamlit)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Plotly](https://img.shields.io/badge/Plotly-Interactive_Charts-3F4F75?logo=plotly&logoColor=white)](https://plotly.com/)

A native FinOps and warehouse observability dashboard built inside **Snowflake (Snowsight)** using **Streamlit in Snowflake (SiS)**. It tracks virtual warehouse credit consumption, evaluates compute vs. cloud-service spend, diagnoses query concurrency and queueing bottlenecks, and isolates high-cost queries directly from `SNOWFLAKE.ACCOUNT_USAGE`—without external hosting, RSA keys, or hardcoded credentials.

> **Attribution:** Inspired by [PasupathyDeva/snowwatch-monitor](https://github.com/PasupathyDeva/snowwatch-monitor) and re-engineered into a self-contained, SSO-authenticated Streamlit in Snowflake application.

---

## 📸 Dashboard Preview

![Dashboard Overview](assets/dashboard_overview.png)

![Query Breakdown and Warehouse Efficiency](assets/query_efficiency.png)

---

## ✨ Key Features

- **Native SSO Authentication:** Runs directly inside Snowsight's container runtime using `st.connection("snowflake")`, inheriting active user RBAC and SSO sessions with no `.env` files or external connectors.
- **Interactive FinOps Controls:** Filter dynamically across single or multiple virtual warehouses, adjust the lookback window (`1–90` days), and clear cached results on demand via **Refresh Data**.
- **Executive Spend & Usage KPIs:** Summarizes total credits consumed, estimated USD cost (based on a configurable per-credit rate), and total query volume.
- **Multi-Warehouse & Time-Series Metering:** Compares credit burn across warehouses and breaks down daily and hourly trends into **Compute Credits** and **Cloud Services Credits**.
- **Query Workload Breakdown:** Aggregates execution count, elapsed time (seconds), data scanned (GB), and rows produced across `SELECT`, `INSERT`, `COPY`, `MERGE`, and `CREATE_TABLE_AS_SELECT` operations.
- **Warehouse Efficiency Diagnostics:** Joins `WAREHOUSE_LOAD_HISTORY`, `WAREHOUSE_METERING_HISTORY`, and `QUERY_HISTORY` to surface average running queries, queue load, active hours, average queue time, and average execution time.
- **Lazy-Loaded Expensive Query Inspector:** Uses on-demand loading (`st.checkbox`) and TTL caching (`@st.cache_data`) to retrieve the top 10 longest-running queries and estimate per-query credit and dollar costs based on warehouse T-shirt size.

---

## 🏗️ Architecture & Metadata Sources

```text
┌───────────────────────────────────────────────────────────────────┐
│                    SNOWFLAKE.ACCOUNT_USAGE                        │
│  • WAREHOUSE_METERING_HISTORY   • QUERY_HISTORY                   │
│  • WAREHOUSE_LOAD_HISTORY       • SHOW WAREHOUSES                 │
└─────────────────────────────────┬─────────────────────────────────┘
                                  │ Native Snowpark / SQL (SSO)
                                  ▼
┌───────────────────────────────────────────────────────────────────┐
│           STREAMLIT IN SNOWFLAKE (Container Runtime)              │
│  • st.connection("snowflake") — Inherited RBAC & SSO Session      │
│  • @st.cache_data (300s TTL) + Lazy-Loaded Heavy Query Profiling  │
│  • Interactive Plotly Charts & Pandas Aggregations                │
└───────────────────────────────────────────────────────────────────┘
```

---

## 📂 Repository Structure

```text
snowflake-credit-monitor/
├── .streamlit/
│   └── config.toml          # Streamlit UI configuration
├── assets/
│   ├── dashboard_overview.png
│   └── query_efficiency.png
├── .gitignore
├── README.md
├── pyproject.toml           # Python 3.11 dependencies (Streamlit, Snowpark, Pandas, Plotly)
├── snowflake.yml            # Streamlit in Snowflake deployment definition
└── streamlit_app.py         # Self-contained dashboard application
```

---

## 🚀 Setup & Deployment in Snowsight

### 1. Prerequisites
Ensure your Snowflake role has:
- `IMPORTED PRIVILEGES ON DATABASE SNOWFLAKE` (required to query `SNOWFLAKE.ACCOUNT_USAGE` views)
- `USAGE` on an active virtual warehouse (an `X-Small` warehouse is sufficient)
- `CREATE STREAMLIT` privilege in your target database and schema

### 2. Deploy in Snowsight
1. Open **Snowsight** and navigate to **Projects → Streamlit → + Streamlit App**.
2. Select **Container Runtime**, choose your target database, schema, and warehouse, and click **Create**.
3. Upload or paste **`streamlit_app.py`**, **`pyproject.toml`**, and **`snowflake.yml`** into the app workspace.
4. Click **Run** in the top-right corner to launch the dashboard.

### 3. Configuration (Optional)
Update the constants at the top of `streamlit_app.py` to match your environment:

```python
CACHE_TTL = 300                 # Query cache duration in seconds (default: 5 minutes)
CREDIT_RATE = 3.0               # USD per Snowflake credit (adjust to your contract rate)
DEFAULT_WAREHOUSE = "COMPUTE_WH"
```

---

## 🛠️ Tech Stack

- **Cloud Data Platform:** Snowflake (`SNOWFLAKE.ACCOUNT_USAGE`, Streamlit in Snowflake)
- **Language & Frameworks:** Python 3.11, Streamlit, Snowpark Python
- **Data Processing & Visualization:** Pandas, Plotly Express