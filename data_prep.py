"""
data_prep.py
------------
Turns the raw CSVs (one file per stock, straight from NSE, plus one NIFTY 50
index file) into two clean, analysis-ready files:

    data/processed/stocks_combined.csv   -> long format: one row per (date, stock)
    data/processed/nifty50_index.csv     -> one row per date, for the index itself

Run with:  python data_prep.py
"""

import pandas as pd
from pathlib import Path

# -----------------------------------------------------------------
# 1. Paths. Using Path objects (not plain strings) means "/" works
#    the same on Windows, Mac, and Linux, and lets us use .glob().
# -----------------------------------------------------------------
RAW_DIR = Path("data/raw")
STOCKS_DIR = RAW_DIR / "stocks"
PROCESSED_DIR = Path("data/processed")
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)  # make the folder if it's not already there

# -----------------------------------------------------------------
# 2. Sector / company-name lookup table (one row per stock symbol).
#    We'll attach this to every price row later so the dashboard can
#    group and filter by sector (e.g. "show me all Banking stocks").
# -----------------------------------------------------------------
metadata = pd.read_csv(STOCKS_DIR / "stock_metadata.csv")
metadata = metadata.rename(
    columns={"Company Name": "company_name", "Industry": "industry", "Symbol": "symbol"}
)
metadata = metadata[["symbol", "company_name", "industry"]]

print("Metadata loaded:", metadata.shape, "companies")
print(metadata.head())

# -----------------------------------------------------------------
# 3. Read every per-stock CSV and stack them into ONE long dataframe.
#    "Long format" means: instead of 50 separate tables (or 50 columns),
#    every row is (date, symbol, price...). This is the shape pandas,
#    groupby, and plotly all work best with.
# -----------------------------------------------------------------
stock_files = sorted(STOCKS_DIR.glob("*.csv"))
stock_files = [f for f in stock_files if f.name != "stock_metadata.csv"]
print(f"\nFound {len(stock_files)} stock files")

frames = []  # we'll collect one small dataframe per stock here, then glue them together once
for file in stock_files:
    df = pd.read_csv(
        file,
        usecols=["Date", "Symbol", "Open", "High", "Low", "Close", "Volume"],
        parse_dates=["Date"],
    )
    frames.append(df)

# pd.concat stacks all 50 dataframes on top of each other (like UNION ALL in SQL)
stocks = pd.concat(frames, ignore_index=True)
stocks.columns = [c.lower() for c in stocks.columns]  # lowercase column names -> easier to type later
stocks = stocks.sort_values(["symbol", "date"]).reset_index(drop=True)

print("\nCombined stock table shape:", stocks.shape)
print(stocks.head())
print(stocks["symbol"].nunique(), "unique symbols,",
      stocks["date"].min().date(), "to", stocks["date"].max().date())

# -----------------------------------------------------------------
# 3b. Fix historical ticker renames.
#     Indian companies renamed/rebranded tickers many times over 20 years
#     (e.g. Infosys Technologies -> Infosys, UTI Bank -> Axis Bank).
#     The raw files use whatever symbol was live *at the time*, so the
#     same company shows up under two different symbols across history.
#     We confirmed each mapping below by checking that the old symbol's
#     last trading day sits right next to the new symbol's first day
#     (no gap, no overlap) -- see the exploration step.
# -----------------------------------------------------------------
SYMBOL_RENAMES = {
    "TISCO": "TATASTEEL", "TELCO": "TATAMOTORS", "HINDLEVER": "HINDUNILVR",
    "UTIBANK": "AXISBANK", "HEROHONDA": "HEROMOTOCO", "MUNDRAPORT": "ADANIPORTS",
    "ZEETELE": "ZEEL", "KOTAKMAH": "KOTAKBANK", "SESAGOA": "VEDL", "SSLT": "VEDL",
    "JSWSTL": "JSWSTEEL", "UNIPHOS": "UPL", "BAJAUTOFIN": "BAJFINANCE",
    "HINDALC0": "HINDALCO", "INFOSYSTCH": "INFY", "BHARTI": "BHARTIARTL",
}
stocks["symbol"] = stocks["symbol"].replace(SYMBOL_RENAMES)
print(f"\nAfter fixing renames: {stocks['symbol'].nunique()} unique symbols "
      f"(expected 50)")

# -----------------------------------------------------------------
# 3c. Attach sector / company-name info to every price row.
#     how="left" keeps every price row even if (in theory) a symbol
#     had no metadata match -- we check for that explicitly after.
# -----------------------------------------------------------------
stocks = stocks.merge(metadata, on="symbol", how="left")
missing_sector = stocks[stocks["industry"].isna()]["symbol"].unique()
print("Symbols with no sector match after merge:", missing_sector)

# -----------------------------------------------------------------
# 3d. Daily return per stock.
#     .groupby("symbol") makes sure day-1's return for INFY is
#     computed against INFY's own previous day -- NOT against
#     whatever random stock happened to be the row above it.
#     pct_change() = (today - yesterday) / yesterday
# -----------------------------------------------------------------
stocks = stocks.sort_values(["symbol", "date"]).reset_index(drop=True)
stocks["daily_return"] = stocks.groupby("symbol")["close"].pct_change()

stocks.to_csv(PROCESSED_DIR / "stocks_combined.csv", index=False)
print(f"\nSaved stocks_combined.csv -> {stocks.shape[0]:,} rows, "
      f"{stocks['symbol'].nunique()} stocks")

# -----------------------------------------------------------------
# 4. Clean the NIFTY 50 INDEX file (separate from individual stocks).
#    This file has "Adj Close" and "Close" -- for an index (not a
#    single stock) there are no dividends to adjust for, so the two
#    columns are identical; we just keep "close".
# -----------------------------------------------------------------
index_df = pd.read_csv(RAW_DIR / "nifty50_index_raw.csv", parse_dates=["Date"])
index_df.columns = [c.lower().replace(" ", "_") for c in index_df.columns]
index_df = index_df[["date", "open", "high", "low", "close", "volume"]]
index_df = index_df.sort_values("date").reset_index(drop=True)
index_df["daily_return"] = index_df["close"].pct_change()

index_df.to_csv(PROCESSED_DIR / "nifty50_index.csv", index=False)
print(f"Saved nifty50_index.csv -> {index_df.shape[0]:,} rows, "
      f"{index_df['date'].min().date()} to {index_df['date'].max().date()}")

# also save a trimmed metadata file (drop INFRATEL note isn't needed here,
# the app will just show whichever symbols actually have price history)
metadata.to_csv(PROCESSED_DIR / "stock_metadata.csv", index=False)
print("\nAll done.")
