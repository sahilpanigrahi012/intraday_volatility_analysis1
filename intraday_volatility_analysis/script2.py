# analyze_sector_momentum.py
"""
Reads nse_intraday_data.csv and identifies
the sector with the highest average intraday % change.
"""

import pandas as pd

def analyze_intraday_volatility(file_path=r"C:\Users\Sahilsagar\Desktop\nse_intraday_data.csv"):
    try:
        df = pd.read_csv(file_path)
    except FileNotFoundError:
        print(" Data file not found. Run fetch_nse_data.py first.")
        return

    df = df.dropna(subset=["current_price", "previous_close", "sector"])
    df["percent_change"] = ((df["current_price"] - df["previous_close"]) / df["previous_close"]) * 100

    sector_summary = df.groupby("sector")["percent_change"].mean().reset_index()
    top_sector = sector_summary.sort_values(by="percent_change", ascending=False).head(1)

    print("\n Sector-wise Average Intraday % Change:\n")
    print(sector_summary.sort_values(by="percent_change", ascending=False).to_string(index=False))

    if not top_sector.empty:
        sector_name = top_sector.iloc[0]["sector"]
        avg_change = top_sector.iloc[0]["percent_change"]
        print(f"\n Sector with highest average intraday % change: {sector_name}")
        print(f" Average % Change: {avg_change:.2f}%")
    else:
        print("No valid sector data available.")

if __name__ == "__main__":
    analyze_intraday_volatility()
