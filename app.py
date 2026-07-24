"""
app.py
------
Streamlit dashboard: 20 years of Indian stock market performance.
Run with:  streamlit run app.py
"""

import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from pathlib import Path

# -------------------------------------------------------------------
# st.set_page_config MUST be the first Streamlit command in the script.
# layout="wide" uses the full browser width instead of a narrow centered
# column -- important for a dashboard with side-by-side charts.
# -------------------------------------------------------------------
st.set_page_config(
    page_title="Indian Stock Market Dashboard",
    page_icon="📈",
    layout="wide",
)

DATA_DIR = Path("data/processed")


@st.cache_data
def load_stocks() -> pd.DataFrame:
    """Load the 49-stock, 2000-2021 combined dataset once and cache it."""
    df = pd.read_csv(DATA_DIR / "stocks_combined.csv", parse_dates=["date"])
    return df


@st.cache_data
def load_index() -> pd.DataFrame:
    """Load the NIFTY 50 index dataset (2007-2026) once and cache it."""
    df = pd.read_csv(DATA_DIR / "nifty50_index.csv", parse_dates=["date"])
    return df


# Calling these functions is now cheap -- the *first* call reads the CSVs,
# every call after that (triggered by any widget interaction) just returns
# the same dataframe from memory.
stocks = load_stocks()
index_df = load_index()

st.title("📈 20 Years of the Indian Stock Market")

# =====================================================================
# SIDEBAR -- all the user's choices live here and control what the
# rest of the page shows. Streamlit widgets return their current value
# directly (no on_change callbacks needed for simple cases).
# =====================================================================
st.sidebar.header("Controls")

view_mode = st.sidebar.radio(
    "What do you want to look at?",
    options=["NIFTY 50 Index", "Single Stock", "Compare Stocks"],
)

# --- Sector filter + stock picker (only meaningful for stock views,
#     but we compute the list unconditionally since it's cheap and
#     keeps the code simpler than duplicating it in two branches). ---
sectors = sorted(stocks["industry"].dropna().unique())
selected_sector = st.sidebar.selectbox("Sector", options=["All"] + sectors)

if selected_sector == "All":
    sector_filtered = stocks
else:
    sector_filtered = stocks[stocks["industry"] == selected_sector]

available_symbols = sorted(sector_filtered["symbol"].unique())

if view_mode == "Single Stock":
    selected_symbol = st.sidebar.selectbox("Stock", options=available_symbols)
elif view_mode == "Compare Stocks":
    selected_symbols = st.sidebar.multiselect(
        "Stocks to compare",
        options=available_symbols,
        default=available_symbols[:4],  # first 4 as a sane starting point
    )

# --- Date range slider ---
# Different views have different valid date ranges (stocks stop in
# 2021, the index continues to 2026), so we pick the right min/max
# depending on view_mode before building the slider.
if view_mode == "NIFTY 50 Index":
    min_date, max_date = index_df["date"].min(), index_df["date"].max()
else:
    min_date, max_date = stocks["date"].min(), stocks["date"].max()

date_range = st.sidebar.slider(
    "Date range",
    min_value=min_date.to_pydatetime(),
    max_value=max_date.to_pydatetime(),
    value=(min_date.to_pydatetime(), max_date.to_pydatetime()),
)

st.sidebar.caption(
    "Data: NIFTY 50 index (2007–2026) and 49 index-constituent stocks "
    "(2000–2021). See the note at the bottom of the page for details."
)

# =====================================================================
# ANALYTICS HELPERS
# These take a plain (date, close) dataframe and return the numbers
# every view needs, so we write the math once and reuse it everywhere.
# =====================================================================

def filter_by_date(df: pd.DataFrame, start, end) -> pd.DataFrame:
    """Keep only rows between start and end (inclusive)."""
    mask = (df["date"] >= pd.Timestamp(start)) & (df["date"] <= pd.Timestamp(end))
    return df.loc[mask].sort_values("date")


def compute_kpis(df: pd.DataFrame, price_col: str = "close") -> dict:
    """Given a date-sorted dataframe, return CAGR / volatility / drawdown etc."""
    prices = df[price_col]
    first_price, last_price = prices.iloc[0], prices.iloc[-1]
    n_days = (df["date"].iloc[-1] - df["date"].iloc[0]).days
    n_years = max(n_days / 365.25, 1e-6)  # avoid divide-by-zero on tiny ranges

    total_return_pct = (last_price / first_price - 1) * 100
    cagr_pct = ((last_price / first_price) ** (1 / n_years) - 1) * 100

    daily_returns = prices.pct_change().dropna()
    ann_volatility_pct = daily_returns.std() * np.sqrt(252) * 100

    running_max = prices.cummax()
    drawdown = prices / running_max - 1  # 0 at new highs, negative below a prior peak
    max_drawdown_pct = drawdown.min() * 100

    return {
        "current_price": last_price,
        "total_return_pct": total_return_pct,
        "cagr_pct": cagr_pct,
        "ann_volatility_pct": ann_volatility_pct,
        "max_drawdown_pct": max_drawdown_pct,
        "drawdown_series": drawdown,
    }


def show_kpi_row(kpis: dict, price_label: str = "Current level"):
    """Render the 5 headline numbers as Streamlit's built-in metric cards."""
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(price_label, f"{kpis['current_price']:,.2f}")
    c2.metric("CAGR", f"{kpis['cagr_pct']:.2f}%")
    c3.metric("Annualized volatility", f"{kpis['ann_volatility_pct']:.2f}%")
    c4.metric("Max drawdown", f"{kpis['max_drawdown_pct']:.2f}%")


# =====================================================================
# MAIN CONTENT -- branches on the view_mode chosen in the sidebar
# =====================================================================

if view_mode == "NIFTY 50 Index":
    df = filter_by_date(index_df, date_range[0], date_range[1])

    if len(df) < 2:
        st.warning("Pick a wider date range -- not enough data points selected.")
        st.stop()

    kpis = compute_kpis(df)
    show_kpi_row(kpis, price_label="NIFTY 50 level")

    # --- Price chart with 50-day and 200-day moving averages ---
    # A moving average is just the mean of the last N closing prices,
    # recomputed for every day -- it smooths out daily noise so the
    # underlying trend is easier to see. 50/200-day are the standard
    # "short-term" vs "long-term" trend lines traders watch.
    df = df.copy()
    df["ma50"] = df["close"].rolling(window=50).mean()
    df["ma200"] = df["close"].rolling(window=200).mean()

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df["date"], y=df["close"], name="NIFTY 50", line=dict(width=1.5)))
    fig.add_trace(go.Scatter(x=df["date"], y=df["ma50"], name="50-day MA", line=dict(width=1, dash="dot")))
    fig.add_trace(go.Scatter(x=df["date"], y=df["ma200"], name="200-day MA", line=dict(width=1, dash="dot")))
    fig.update_layout(
        title="NIFTY 50 -- price and moving averages",
        xaxis_title="Date", yaxis_title="Index level",
        height=450, hovermode="x unified",
    )
    st.plotly_chart(fig, width="stretch")

    # --- Drawdown chart ("underwater plot") ---
    # Shows the same information as max_drawdown above, but for every
    # single day instead of just the worst one -- makes it easy to see
    # HOW LONG the index stayed underwater after a crash (e.g. 2008, 2020).
    dd_fig = go.Figure()
    dd_fig.add_trace(go.Scatter(
        x=df["date"], y=kpis["drawdown_series"] * 100,
        fill="tozeroy", name="Drawdown", line=dict(color="crimson", width=1),
    ))
    dd_fig.update_layout(
        title="Drawdown from all-time high (%)",
        xaxis_title="Date", yaxis_title="Drawdown (%)",
        height=300,
    )
    st.plotly_chart(dd_fig, width="stretch")

    # --- Calendar-year returns ---
    # resample("YE") groups the daily rows into one bucket per calendar
    # year; .last() takes that year's final close. pct_change() on that
    # yearly series gives us "how much did the index gain/lose that year".
    yearly = df.set_index("date")["close"].resample("YE").last()
    yearly_returns = yearly.pct_change().dropna() * 100
    yearly_returns.index = yearly_returns.index.year

    bar_fig = px.bar(
        x=yearly_returns.index, y=yearly_returns.values,
        color=(yearly_returns.values > 0),
        color_discrete_map={True: "seagreen", False: "crimson"},
        labels={"x": "Year", "y": "Return (%)"},
        title="NIFTY 50 -- calendar-year returns",
    )
    bar_fig.update_layout(showlegend=False, height=350)
    st.plotly_chart(bar_fig, width="stretch")

else:
    st.info(f"'{view_mode}' view is coming in the next part of the build.")
