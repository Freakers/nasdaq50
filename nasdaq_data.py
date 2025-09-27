import yfinance as yf
import pandas as pd
import requests
from typing import List, Optional
import argparse
from datetime import date, timedelta

# --- Constants ---
DAYS_OF_DATA = 100
HIGH_OPEN_THRESHOLD_PERCENT = 3.0
HISTORICAL_DATA_FILENAME = "sp500_top50_historical_data.csv"
HIGH_OPENERS_FILENAME = "high_openers_results.csv"

# --- Functions ---
def get_dynamic_top_50_tickers() -> Optional[List[str]]:
    """
    Fetches the current S&P 500 components and returns the top 50 by market cap.

    Returns:
        Optional[List[str]]: A list of the top 50 ticker symbols, or None on error.
    """
    print("Fetching current S&P 500 components...")
    try:
        # Scrape the list of S&P 500 companies from Wikipedia
        # We need to set a User-Agent header to avoid HTTP 403 Forbidden error
        url = 'https://en.wikipedia.org/wiki/List_of_S%26P_500_companies'
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.114 Safari/537.36'
        }
        response = requests.get(url, headers=headers)
        sp500_table = pd.read_html(response.text)
        sp500_df = sp500_table[0]
        # The ticker symbol is in the 'Symbol' column
        tickers = sp500_df['Symbol'].tolist()
        print(f"Found {len(tickers)} S&P 500 components. Fetching market caps...")

        # Replace dots in tickers (e.g., BRK.B -> BRK-B) to match yfinance format
        tickers = [t.replace('.', '-') for t in tickers]

        # Fetch info for all tickers at once, much faster than one by one
        ticker_data = yf.Tickers(tickers)
        market_caps = [(ticker, ticker_data.tickers[ticker].info.get('marketCap', 0)) for ticker in tickers]

        # Sort by market cap in descending order and get the top 50
        market_caps.sort(key=lambda x: x[1], reverse=True)
        top_50 = [ticker for ticker, cap in market_caps[:50]]
        return top_50
    except Exception as e:
        print(f"Failed to get dynamic S&P 500 list: {e}")
        return None

def get_sp500_top_50_data(days: int = 100, use_cache: bool = True) -> Optional[pd.DataFrame]:
    """
    Fetches historical data for the top 50 S&P 500 stocks and the VIX index.

    Args:
        days (int): The number of past trading days to retrieve data for.

    Returns:
        pandas.DataFrame: A DataFrame containing the historical data for all stocks,
                          including the VIX, or None if an error occurs.
    """
    # Since the list is dynamic, we should always re-fetch the data.
    # The user wants the file created every time, so we bypass the cache.
    if not use_cache:
        print("Cache is disabled. Proceeding with fresh download.")
    else:
        # This block is now effectively bypassed by the --no-cache default
        pass

    top_50_tickers = get_dynamic_top_50_tickers()
    if not top_50_tickers:
        print("Could not retrieve the top 50 tickers. Aborting.")
        return None

    # Add the VIX index to our list of tickers to download
    tickers_to_download = top_50_tickers + ['^VIX']
    print("Downloading data...")
    try:
        # Download historical data for a sufficient period to get the required number of trading days.
        # "6mo" is a safe bet to get at least 100 trading days.
        data = yf.download(tickers_to_download, period="6mo", auto_adjust=False)
        if data.empty:
            print("No data downloaded. Check your ticker symbols and network connection.")
            return None
    except Exception as e:
        print(f"An error occurred during download: {e}")
        return None

    print("Data download complete.")

    # We only need the OHLC and Volume data
    ohlcv_data = data[['Open', 'High', 'Low', 'Close', 'Volume']]

    # Separate VIX data
    vix_data = data['Close']['^VIX'].rename('VIX')

    # Prepare the main dataframe
    all_stocks_data = ohlcv_data.stack(level=1).rename_axis(['Date', 'Ticker']).reset_index()

    # Merge VIX data with the main dataframe
    final_data = pd.merge(all_stocks_data, vix_data, on='Date', how='left')

    # CRITICAL: Filter to the last N days AFTER loading from cache or download
    final_data = final_data.groupby('Ticker').tail(days).reset_index(drop=True)

    return final_data

def save_data_to_csv(dataframe: pd.DataFrame, filename: str) -> None:
    """
    Saves a DataFrame to a CSV file.

    Args:
        dataframe (pandas.DataFrame): The DataFrame to save.
        filename (str): The name of the output CSV file.
    """
    if dataframe is not None:
        print(f"Saving data to {filename}...")
        dataframe.to_csv(filename, index=False)
        print("Data saved successfully.")

def find_opening_gaps(dataframe: pd.DataFrame, threshold: float = 3.0) -> Optional[pd.DataFrame]:
    """
    Finds stocks with an opening price 'threshold'% different (higher or lower) than the previous day's close.

    Args:
        dataframe (pandas.DataFrame): The DataFrame containing stock data.
        threshold (float): The percentage threshold for identifying a significant gap.

    Returns:
        pandas.DataFrame: DataFrame containing the high opener results, or None if no results found.
    """
    if dataframe is None:
        return None

    print(f"\nAnalyzing for stocks that gapped up or down by {threshold}% or more...")

    # Sort data by Ticker and Date to ensure correct previous day's close
    dataframe = dataframe.sort_values(by=['Ticker', 'Date'])

    # Calculate previous day's close for each stock
    dataframe['Prev_Close'] = dataframe.groupby('Ticker')['Close'].shift(1)

    # Calculate the percentage change from previous close to current open
    dataframe['Open_Change_%'] = ((dataframe['Open'] - dataframe['Prev_Close']) / dataframe['Prev_Close']) * 100

    # Filter for stocks that meet the absolute threshold for gap up or gap down
    opening_gaps = dataframe[dataframe['Open_Change_%'].abs() >= threshold]

    if opening_gaps.empty:
        print("No stocks met the specified gap criteria.")
        return None
    else:
        print("Found stocks with significant opening gaps:")
        for index, row in opening_gaps.iterrows():
            print(
                f"  - Date: {row['Date'].strftime('%Y-%m-%d')}, "
                f"Ticker: {row['Ticker']}, "
                f"Prev Close: ${row['Prev_Close']:.2f}, "
                f"Open: ${row['Open']:.2f}, "
                f"Change: {row['Open_Change_%']:.2f}%"
            )
        
        # --- Add post-open performance metrics ---
        # Calculate the change from the open price to the day's high
        opening_gaps['Intraday_High_Change_%'] = ((opening_gaps['High'] - opening_gaps['Open']) / opening_gaps['Open']) * 100
        # Calculate the change from the open price to the day's close
        opening_gaps['Intraday_Close_Change_%'] = ((opening_gaps['Close'] - opening_gaps['Open']) / opening_gaps['Open']) * 100

        # Return the filtered DataFrame with relevant columns
        result_df = opening_gaps[[
            'Date', 'Ticker', 'Prev_Close', 'Open', 'Open_Change_%',
            'High', 'Low', 'Close', 'Volume', 'VIX',
            'Intraday_High_Change_%', 'Intraday_Close_Change_%'
        ]].copy()
        return result_df

def save_high_openers_to_csv(dataframe: Optional[pd.DataFrame], filename: str, threshold: float) -> None:
    """
    Saves high opener results to a CSV file.

    Args:
        dataframe (pandas.DataFrame): The DataFrame containing high opener results.
        filename (str): The name of the output CSV file.
    """
    if dataframe is not None and not dataframe.empty:
        print(f"\nSaving high opener results to {filename}...")
        dataframe.to_csv(filename, index=False)
        print(f"High opener results saved successfully to {filename}.")

        # --- Add Analysis Summary ---
        gap_ups = dataframe[dataframe['Open_Change_%'] > 0]
        gap_downs = dataframe[dataframe['Open_Change_%'] < 0]

        print("\n--- Analysis Summary ---")
        print(f"Found {len(dataframe)} total instances of gaps >= {threshold}%.")
        print(f"  - Gap Ups: {len(gap_ups)}")
        print(f"  - Gap Downs: {len(gap_downs)}")
        
        if not gap_ups.empty:
            print(f"\nAverage Gap Up Performance:")
            print(f"  - Avg. Opening Gap: +{gap_ups['Open_Change_%'].mean():.2f}%")
            print(f"  - Avg. Intraday Gain to Close: {gap_ups['Intraday_Close_Change_%'].mean():.2f}%")
        if not gap_downs.empty:
            print(f"\nAverage Gap Down Performance:")
            print(f"  - Avg. Opening Gap: {gap_downs['Open_Change_%'].mean():.2f}%")
            print(f"  - Avg. Intraday Gain to Close: {gap_downs['Intraday_Close_Change_%'].mean():.2f}%")
        print("------------------------")
    else:
        print("No high opener results to save.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Analyze NASDAQ stock data for high-opening tickers.")
    parser.add_argument("-d", "--days", type=int, default=DAYS_OF_DATA,
                        help=f"Number of recent trading days to analyze (default: {DAYS_OF_DATA})")
    parser.add_argument("-t", "--threshold", type=float, default=HIGH_OPEN_THRESHOLD_PERCENT,
                        help=f"The percentage threshold for a high open (default: {HIGH_OPEN_THRESHOLD_PERCENT})")
    parser.add_argument("--use-cache", action="store_true",
                        help="Use cached data file if available (not recommended with dynamic tickers).")
    
    args = parser.parse_args()

    # 1. Get the historical data
    # By default, caching is disabled to ensure the dynamic list is always used.
    historical_data = get_sp500_top_50_data(days=args.days, use_cache=args.use_cache)

    if historical_data is not None:
        # 2. Save the data to a CSV file
        save_data_to_csv(historical_data, filename=HISTORICAL_DATA_FILENAME)

        # 3. Find and display stocks with a high opening price
        high_openers_results = find_opening_gaps(historical_data, threshold=args.threshold)
        
        # 4. Save the high opener results to a separate CSV file
        save_high_openers_to_csv(high_openers_results, filename=HIGH_OPENERS_FILENAME, threshold=args.threshold)