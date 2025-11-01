# fetch_nse_data.py
"""
Fetches NSE stock data (symbol, sector, current price, previous close)
and saves to nse_intraday_data.csv
"""

import yfinance as yf
import pandas as pd
import time

def fetch_nse_data():
    print(" Fetching NSE stock data...")

    # NSE tickers (you can replace with a dynamic NSE list later)
    tickers = [
        "INFY.NS", "TCS.NS", "HDFCBANK.NS", "ICICIBANK.NS", "RELIANCE.NS",
        "SBIN.NS", "AXISBANK.NS", "WIPRO.NS", "HCLTECH.NS", "KOTAKBANK.NS",
        "ADANIPORTS.NS", "TITAN.NS", "MARUTI.NS", "ULTRACEMCO.NS", "ITC.NS",
        "BAJFINANCE.NS", "ONGC.NS", "POWERGRID.NS", "ASIANPAINT.NS", "LT.NS"
    ]

    # Simulated sector mapping
    sector_map = {
        "INFY.NS": "IT", "TCS.NS": "IT", "WIPRO.NS": "IT", "HCLTECH.NS": "IT",
        "HDFCBANK.NS": "Banking", "ICICIBANK.NS": "Banking", "SBIN.NS": "Banking", "AXISBANK.NS": "Banking", "KOTAKBANK.NS": "Banking",
        "RELIANCE.NS": "Energy", "ONGC.NS": "Energy",
        "ADANIPORTS.NS": "Infrastructure", "LT.NS": "Infrastructure",
        "TITAN.NS": "Consumer Goods", "ITC.NS": "Consumer Goods", "ASIANPAINT.NS": "Consumer Goods",
        "BAJFINANCE.NS": "Finance", "ULTRACEMCO.NS": "Cement", "MARUTI.NS": "Automobile", "POWERGRID.NS": "Utilities"
    }

    all_data = []
    for i, ticker in enumerate(tickers, 1):
        try:
            print(f"[{i}/{len(tickers)}] Fetching {ticker}...")
            stock = yf.Ticker(ticker)
            info = stock.info
            current_price = info.get("currentPrice", None)
            prev_close = info.get("previousClose", None)
            sector = sector_map.get(ticker, "Unknown")

            if current_price and prev_close:
                all_data.append({
                    "symbol": ticker.replace(".NS", ""),
                    "sector": sector,
                    "current_price": current_price,
                    "previous_close": prev_close
                })
            time.sleep(0.2)
        except Exception as e:
            print(f"Error fetching {ticker}: {e}")

    df = pd.DataFrame(all_data)
    df.to_csv("nse_intraday_data.csv", index=False)
    print("✅ Data saved to nse_intraday_data.csv")
    print(df.head())

if __name__ == "__main__":
    fetch_nse_data()
