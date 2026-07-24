# Indian Stock Market Dashboard (Streamlit)

A dashboard analyzing long-term performance of the Indian stock market —
built and explained line by line.

## How to run it

```bash
cd nifty-dashboard
pip install -r requirements.txt
streamlit run app.py
```

It will open at http://localhost:8501

## Project structure

```
nifty-dashboard/
├── data/
│   ├── raw/                  # original source files, untouched
│   │   ├── nifty50_index_raw.csv
│   │   └── stocks/           # 50 individual NSE stock CSVs + metadata
│   └── processed/            # cleaned files the app actually reads
│       ├── nifty50_index.csv
│       ├── stocks_combined.csv
│       └── stock_metadata.csv
├── data_prep.py               # raw -> processed cleaning script
├── app.py                     # the Streamlit dashboard
├── fetch_live_data.py          # (coming next) refreshes data via yfinance
└── requirements.txt
```

## Where the data comes from

- **NIFTY 50 index**, daily OHLCV, **17 Sep 2007 → 13 Apr 2026** (~18.6 years).
- **49 individual NIFTY 50 constituent stocks**, daily OHLCV from NSE,
  **2000 → 30 Apr 2021**. One constituent (Bharti Infratel, merged into
  Indus Towers in Nov 2020) has no standalone price history in this
  dataset and is excluded.
- Several stocks carry **legacy ticker symbols** from before corporate
  renames (e.g. `INFOSYSTCH` → `INFY`, `UTIBANK` → `AXISBANK`,
  `TISCO` → `TATASTEEL`). `data_prep.py` maps these to their current
  symbol — the mapping was verified by checking that each old symbol's
  last trading day sits immediately before the new symbol's first day.

**Important limitation:** because this sandbox's network only reaches a
small whitelist of domains (GitHub, PyPI, npm, etc.) and not Yahoo
Finance or the NSE website, the individual stock data could only be
sourced up to April 2021. `fetch_live_data.py` (built in the next step)
uses `yfinance` to pull current data — run it on your own machine, which
has normal internet access, to refresh everything through today.

## Status

- [x] Data pipeline (`data_prep.py`)
- [x] NIFTY 50 Index view: KPIs, price + moving averages, drawdown,
      calendar-year returns
- [ ] Single Stock view
- [ ] Compare Stocks view (normalized performance + correlation heatmap)
- [ ] `fetch_live_data.py` (yfinance refresh script)
