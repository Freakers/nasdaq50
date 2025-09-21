import yfinance as yf
import pandas as pd
import argparse
from datetime import date, timedelta

# --- Constants ---
DAYS_OF_DATA = 100
HIGH_OPEN_THRESHOLD_PERCENT = 3.0
HISTORICAL_DATA_FILENAME = "sp500_top50_historical_data.csv"
HIGH_OPENERS_FILENAME = "high_openers_results.csv"

# --- Functions ---
def get_sp500_top50_data(days=100, use_cache=True):
    """
    Fetches historical data for the top 50 S&P 500 stocks and the VIX index.

    Args:
        days (int): The number of past trading days to retrieve data for.

    Returns:
        pandas.DataFrame: A DataFrame containing the historical data for all stocks,
                          including the VIX, or None if an error occurs.
    """
    # --- Caching Logic ---
    if use_cache:
        try:
            # Check if the cache file exists and is not empty
            print(f"Attempting to load data from cache file: {HISTORICAL_DATA_FILENAME}...")
            cached_data = pd.read_csv(HISTORICAL_DATA_FILENAME, parse_dates=['Date'])
            if not cached_data.empty:
                print("Successfully loaded data from cache.")
                return cached_data
            print("Cache file is empty. Proceeding to download.")
        except FileNotFoundError:
            print("Cache file not found. Proceeding to download data.")
        except Exception as e:
            print(f"Could not read cache file due to an error: {e}. Proceeding to download.")

    # List of the top 50 tickers in the S&P 500.
    # This list is subject to change and may need to be updated periodically.
    top_50_tickers = [
        'MSFT', 'AAPL', 'NVDA', 'GOOGL', 'AMZN', 'META', 'GOOG', 'BRK-B',
        'LLY', 'V', 'JPM', 'XOM', 'UNH', 'MA', 'AVGO', 'PG', 'TSLA',
        'JNJ', 'HD', 'COST', 'MRK', 'ABBV', 'CVX', 'CRM', 'BAC', 'ADBE',
        'WMT', 'KO', 'PEP', 'ACN', 'MCD', 'TMO', 'CSCO', 'LIN', 'WFC',
        'INTC', 'ABT', 'INTU', 'ORCL', 'CMCSA', 'PFE', 'DHR', 'CAT', 'IBM',
        'AMD', 'GE', 'NOW', 'AMAT', 'UNP', 'TXN'
    ]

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

    # Ensure we have the last 100 trading days
    final_data = final_data.groupby('Ticker').tail(days).reset_index(drop=True)


    return final_data

def save_data_to_csv(dataframe, filename):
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

def find_high_openers(dataframe, threshold=3.0):
    """
    Finds stocks with an opening price 'threshold'% higher than the previous day's close.

    Args:
        dataframe (pandas.DataFrame): The DataFrame containing stock data.
        threshold (float): The percentage threshold for identifying a high opening.

    Returns:
        pandas.DataFrame: DataFrame containing the high opener results, or None if no results found.
    """
    if dataframe is None:
        return None

    print(f"\nAnalyzing for stocks that opened {threshold}% or higher than previous day's close...")

    # Sort data by Ticker and Date to ensure correct previous day's close
    dataframe = dataframe.sort_values(by=['Ticker', 'Date'])

    # Calculate previous day's close for each stock
    dataframe['Prev_Close'] = dataframe.groupby('Ticker')['Close'].shift(1)

    # Calculate the percentage change from previous close to current open
    dataframe['Open_Change_%'] = ((dataframe['Open'] - dataframe['Prev_Close']) / dataframe['Prev_Close']) * 100

    # Filter for stocks that meet the threshold
    high_openers = dataframe[dataframe['Open_Change_%'] >= threshold]

    if high_openers.empty:
        print("No stocks met the specified opening price criteria in the last 100 trading days.")
        return None
    else:
        print("Stocks that opened 3% or higher than the previous day's close:")
        for index, row in high_openers.iterrows():
            print(
                f"  - Date: {row['Date'].strftime('%Y-%m-%d')}, "
                f"Ticker: {row['Ticker']}, "
                f"Prev Close: ${row['Prev_Close']:.2f}, "
                f"Open: ${row['Open']:.2f}, "
                f"Change: {row['Open_Change_%']:.2f}%"
            )
        
        # --- Add post-open performance metrics ---
        # Calculate the change from the open price to the day's high
        high_openers['Intraday_High_Change_%'] = ((high_openers['High'] - high_openers['Open']) / high_openers['Open']) * 100
        # Calculate the change from the open price to the day's close
        high_openers['Intraday_Close_Change_%'] = ((high_openers['Close'] - high_openers['Open']) / high_openers['Open']) * 100

        # Return the filtered DataFrame with relevant columns
        result_df = high_openers[[
            'Date', 'Ticker', 'Prev_Close', 'Open', 'Open_Change_%',
            'High', 'Low', 'Close', 'Volume', 'VIX',
            'Intraday_High_Change_%', 'Intraday_Close_Change_%'
        ]].copy()
        return result_df

def save_high_openers_to_csv(dataframe, filename, threshold):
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
        avg_open_change = dataframe['Open_Change_%'].mean()
        avg_intraday_high_change = dataframe['Intraday_High_Change_%'].mean()
        avg_intraday_close_change = dataframe['Intraday_Close_Change_%'].mean()

        print("\n--- Analysis Summary ---")
        print(f"Found {len(dataframe)} instances of stocks opening {threshold}% or higher.")
        print(f"Average Opening Gap: {avg_open_change:.2f}%")
        print(f"Average Intraday Gain to High: {avg_intraday_high_change:.2f}%")
        print(f"Average Intraday Gain to Close: {avg_intraday_close_change:.2f}%")
        print("------------------------")
    else:
        print("No high opener results to save.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Analyze NASDAQ stock data for high-opening tickers.")
    parser.add_argument("-d", "--days", type=int, default=DAYS_OF_DATA,
                        help=f"Number of recent trading days to analyze (default: {DAYS_OF_DATA})")
    parser.add_argument("-t", "--threshold", type=float, default=HIGH_OPEN_THRESHOLD_PERCENT,
                        help=f"The percentage threshold for a high open (default: {HIGH_OPEN_THRESHOLD_PERCENT})")
    parser.add_argument("--no-cache", action="store_true",
                        help="Force download and ignore any cached data file.")
    
    args = parser.parse_args()

    # 1. Get the historical data
    # Use cache unless --no-cache flag is present
    historical_data = get_sp500_top50_data(days=args.days, use_cache=not args.no_cache)

    if historical_data is not None:
        # 2. Save the data to a CSV file
        save_data_to_csv(historical_data, filename=HISTORICAL_DATA_FILENAME)

        # 3. Find and display stocks with a high opening price
        high_openers_results = find_high_openers(historical_data, threshold=args.threshold)
        
        # 4. Save the high opener results to a separate CSV file
        save_high_openers_to_csv(high_openers_results, filename=HIGH_OPENERS_FILENAME, threshold=args.threshold)