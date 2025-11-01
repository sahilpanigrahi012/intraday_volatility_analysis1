#!/usr/bin/env python3
"""
fetch_and_analyze.py

- Scrapes NIFTY 50 constituents (no hardcode).
- Downloads last ~20 calendar days of OHLC from yfinance, then selects last 10 trading sessions.
- Computes 10-session ATR for each stock.
- Scrapes NSE holiday list (fallbacks included) and finds the next upcoming holiday relative to "today".
- Outputs a CSV and prints top stocks sorted by ATR (descending).

Usage:
    python fetch_and_analyze.py
"""

import requests
from bs4 import BeautifulSoup
import pandas as pd
import numpy as np
import datetime as dt
from dateutil import parser as dateparser
import yfinance as yf
import sys
import time

TODAY = dt.date.today()  # script uses local date
# For reproducible runs/testing, you can override TODAY here:
# TODAY = dt.date(2025, 11, 1)

WIKI_NIFTY_URL = "https://en.wikipedia.org/wiki/NIFTY_50"
NSE_HOLIDAY_URL = "https://www.nseindia.com/holidays-for-the-calendar-year-2025"  # generally stable
ZERODHA_HOLIDAY_URL = "https://zerodha.com/marketintel/holiday-calendar/"

def get_nifty_symbols_from_wikipedia():
    print("Scraping NIFTY 50 from Wikipedia...")
    r = requests.get(WIKI_NIFTY_URL, headers={"User-Agent":"Mozilla/5.0"})
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "lxml")
    # wikipedia often has a table under "Constituents" or multiple "wikitable" tables
    tables = soup.find_all("table", {"class":"wikitable"})
    # find table that includes a 'Symbol' header
    for t in tables:
        headers = [th.get_text(strip=True).lower() for th in t.find_all("th")]
        if any("symbol" in h for h in headers):
            df = pd.read_html(str(t))[0]
            # Normalize column containing symbol
            symbol_col = None
            for c in df.columns:
                if "symbol" in str(c).lower():
                    symbol_col = c
                    break
            if symbol_col is None:
                continue
            symbols = df[symbol_col].astype(str).str.strip().tolist()
            # Clean symbols: some may have spaces/newlines
            symbols = [s.replace("\u2013","-").strip() for s in symbols if s and s.strip()]
            print(f"Found {len(symbols)} symbols on Wikipedia.")
            return symbols
    raise RuntimeError("Couldn't find a NIFTY table on Wikipedia.")

def get_nifty_symbols_from_nse():
    # NSE sometimes provides an index constituents page, but NSE may block requests.
    # We try to fetch a simple page; if blocked, caller should fallback.
    print("Attempting to scrape NIFTY 50 from NSE site...")
    try:
        r = requests.get("https://www.nseindia.com/get-quotes/equity?symbol=NIFTY%2050", headers={"User-Agent":"Mozilla/5.0"})
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "lxml")
        # NSE site is JS heavy; fallback to Wikipedia if parsing fails
        # We'll attempt to find a table or JSON in the page; if not, raise
        # (Most reliable approach is to use Wikipedia as fallback)
        raise RuntimeError("NSE site content is dynamic; fallback to Wikipedia recommended.")
    except Exception as e:
        print("NSE scraping not usable (dynamic or blocked). Falling back to Wikipedia.")
        raise

def fetch_ohlc_for_ticker(ticker, lookback_days=20):
    """
    Returns a DataFrame with Date index and columns: Open, High, Low, Close
    We'll request a larger window and then select the last 10 trading days.
    """
    # yfinance expects ticker like 'RELIANCE.NS'
    # we use period param which gets most recent trading days
    for attempt in range(3):
        try:
            data = yf.download(ticker, period=f"{lookback_days}d", progress=False, threads=False)
            if data is None or data.empty:
                return None
            # Ensure Date index and rename columns
            df = data[['Open','High','Low','Close']].copy()
            df = df.dropna(how='all')
            return df
        except Exception as e:
            print(f"yfinance fetch error for {ticker}, attempt {attempt+1}: {e}")
            time.sleep(1)
    return None

def compute_atr_from_df(df, period=10):
    """
    Compute ATR over the last 'period' rows.
    """
    if df is None or len(df) < period + 1:
        return None
    df2 = df.copy().reset_index()
    df2['PrevClose'] = df2['Close'].shift(1)
    df2 = df2.dropna().copy()

    tr1 = df2['High'] - df2['Low']
    tr2 = (df2['High'] - df2['PrevClose']).abs()
    tr3 = (df2['Low'] - df2['PrevClose']).abs()

    #  safer calculation (handles alignment properly)
    df2['TR'] = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

    last_tr = df2['TR'].tail(period)
    if len(last_tr) < period:
        return None
    atr = last_tr.mean()
    return float(atr)



def get_next_holiday(today=TODAY):
    """
    Try to parse holidays from NSE archive PDFs/html; fallback to Zerodha/NiftyIndices if needed.
    Returns (next_holiday_date (datetime.date), holiday_name, source_url)
    """
    candidate_sources = [
        ("nse_holidays_page", "https://www.nseindia.com/resources/exchange-communication-holidays"),
        ("nse_holidays_year", "https://www.nseindia.com/holidays-for-the-calendar-year-2025"),
        ("niftyindices_holiday", "https://www.niftyindices.com/resources/holiday-calendar"),
        ("zerodha_holiday", "https://zerodha.com/marketintel/holiday-calendar/"),
    ]
    found = []
    for name, url in candidate_sources:
        try:
            r = requests.get(url, headers={"User-Agent":"Mozilla/5.0"}, timeout=10)
            r.raise_for_status()
            text = r.text
            soup = BeautifulSoup(text, "lxml")
            # Find date-like strings (pattern dd MMM YYYY, dd Month yyyy) from page text
            # We'll search for tokens that parse to dates.
            tokens = soup.get_text(separator="\n")
            lines = [ln.strip() for ln in tokens.splitlines() if ln.strip()]
            for ln in lines:
                # Heuristics: lines containing digits and month names likely hold holiday rows
                if any(m in ln for m in ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec",
                                          "January","February","March","April","May","June","July","August","September","October","November","December"]):
                    # try to extract date substrings by sliding window
                    parts = ln.split()
                    # attempt to find a date-like substring
                    for i in range(len(parts)):
                        for j in range(i+1, min(i+6, len(parts))+1):
                            seg = " ".join(parts[i:j])
                            try:
                                dtobj = dateparser.parse(seg, dayfirst=True, fuzzy=False)
                                if dtobj:
                                    d = dtobj.date()
                                    if d >= today:
                                        # record candidate; use full line as name
                                        found.append((d, ln, url))
                            except Exception:
                                pass
            if found:
                break
        except Exception as e:
            # skip this source if blocked
            # print(f"holiday source {url} failed: {e}")
            continue

    if not found:
        return None, None, None
    # choose earliest date >= today
    found_sorted = sorted(found, key=lambda x: x[0])
    next_h = found_sorted[0]
    # try to extract a short name from the line
    return next_h[0], next_h[1], next_h[2]

def main():
    print("=== NIFTY50 ATR Analyzer ===")
    print(f"Running for date: {TODAY.isoformat()}")
    # 1) get symbols
    try:
        # try NSE first (often dynamic), then fallback to Wikipedia
        try:
            symbols = get_nifty_symbols_from_nse()
        except Exception:
            symbols = get_nifty_symbols_from_wikipedia()
    except Exception as e:
        print("Failed to obtain NIFTY 50 symbols:", e)
        sys.exit(1)

    # Normalize symbols to yfinance tickers: append .NS (NSE)
    tickers = []
    for s in symbols:
        s_clean = s.strip()
        # some Wikipedia symbols are like 'Bajaj Auto' or have company names - we attempt to keep only stock symbol pattern
        # If string contains spaces and letters (not likely symbol), keep as-is but append .NS and let yfinance fail if invalid
        # Most Wikipedia symbols are correct ticker-like e.g., RELIANCE, TCS, INFY, etc.
        # If symbol already ends with .NS, keep
        if s_clean.endswith(".NS"):
            tickers.append(s_clean)
        else:
            tickers.append(s_clean + ".NS")
    print(f"Prepared {len(tickers)} tickers for yfinance.")

    results = []
    errors = []
    # For each ticker fetch OHLC and compute ATR
    for i, tk in enumerate(tickers, start=1):
        print(f"[{i}/{len(tickers)}] Fetching {tk} ...", end=" ")
        df = fetch_ohlc_for_ticker(tk, lookback_days=30)  # 30 calendar days to be safe
        if df is None or df.empty:
            print("NO DATA")
            errors.append((tk, "no data"))
            continue
        # select the last 10 trading sessions
        last10 = df.tail(10)
        if len(last10) < 10:
            print(f"only {len(last10)} sessions, skipping")
            errors.append((tk, f"only {len(last10)} sessions"))
            continue
        atr = compute_atr_from_df(df, period=10)
        if atr is None:
            errors.append((tk, "atr-failed"))
            print("ATR failed")
            continue
        results.append({"ticker": tk, "ATR": atr})
        print(f"OK (ATR={atr:.4f})")
        # small sleep to be polite
        time.sleep(0.1)

    if not results:
        print("No ATR results computed. Exiting.")
        sys.exit(1)

    df_res = pd.DataFrame(results)
    df_res = df_res.sort_values("ATR", ascending=False).reset_index(drop=True)

    # Find next holiday
    nh_date, nh_line, nh_src = get_next_holiday(TODAY)
    if nh_date:
        print("\nNext upcoming NSE holiday (as found by scraping):")
        print(f"  Date: {nh_date.isoformat()}   Info: {nh_line}")
        holiday_used = f"{nh_date.isoformat()} - {nh_line}"
    else:
        print("\nCould not determine the next holiday from scraped sources.")
        holiday_used = "Unknown"

    # Output top results
    out_csv = "nifty50_atr_results.csv"
    df_res.to_csv(out_csv, index=False)
    print(f"\nSaved ATR results to {out_csv}\n")
    print("=== Top 20 by ATR ===")
    pd.set_option("display.float_format", lambda x: f"{x:.4f}")
    print(df_res.head(20).to_string(index=False))

    # Print a concise output for downstream reporting
    print("\n--- Summary (concise) ---")
    print(f"Next holiday used for calculation: {holiday_used}")
    print("Top 10 NIFTY 50 stocks by 10-session ATR (ticker, ATR):")
    for idx, row in df_res.head(10).iterrows():
        print(f"{idx+1:2d}. {row['ticker']:12s}  ATR={row['ATR']:.4f}")

if __name__ == "__main__":
    main()
