import yfinance as yf
import pandas as pd
from datetime import date, timedelta
from typing import List, Optional

# --- Constants ---
DAYS_OF_DATA = 100
HIGH_OPEN_THRESHOLD_PERCENT = 3.0
HISTORICAL_DATA_FILENAME = "sp500_top50_historical_data.csv"
HIGH_OPENERS_FILENAME = "high_openers_results.csv"

# List of the top 50 tickers in the S&P 500.
# This list is subject to change and may need to be updated periodically.
TOP_50_TICKERS = [
    'MSFT', 'AAPL', 'NVDA', 'GOOGL', 'AMZN', 'META', 'GOOG', 'BRK-B',
    'LLY', 'V', 'JPM', 'XOM', 'UNH', 'MA', 'AVGO', 'PG', 'TSLA',
    'JNJ', 'HD', 'COST', 'MRK', 'ABBV', 'CVX', 'CRM', 'BAC', 'ADBE',
    'WMT', 'KO', 'PEP', 'ACN', 'MCD', 'TMO', 'CSCO', 'LIN', 'WFC',
    'INTC', 'ABT', 'INTU', 'ORCL', 'CMCSA', 'PFE', 'DHR', 'CAT', 'IBM',
    'AMD', 'GE', 'NOW', 'AMAT', 'UNP', 'TXN'
]

# --- Functions ---
def get_sp500_top50_data(days: int = 100) -> Optional[pd.DataFrame]:
    """
    Fetches historical data for the top 50 S&P 500 stocks and the VIX index.

    Args:
        days (int): The number of past trading days to retrieve data for.

    Returns:
        Optional[pd.DataFrame]: A DataFrame with historical data, or None on error.
    """
    # Add the VIX index to our list of tickers to download
    tickers_to_download = TOP_50_TICKERS + ['^VIX']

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

def find_high_openers(dataframe: pd.DataFrame, threshold: float = 3.0) -> Optional[pd.DataFrame]:
    """
    Finds stocks with an opening price 'threshold'% higher than the previous day's close.

    Args:
        dataframe (pandas.DataFrame): The DataFrame containing stock data.
        threshold (float): The percentage threshold for identifying a high opening.

    Returns:
        Optional[pd.DataFrame]: DataFrame with high opener results, or None if none found.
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
        
        # Return the filtered DataFrame with relevant columns
        result_df = high_openers[['Date', 'Ticker', 'Prev_Close', 'Open', 'High', 'Low', 'Close', 'Volume', 'VIX', 'Open_Change_%']].copy()
        return result_df

def save_high_openers_to_csv(dataframe: Optional[pd.DataFrame], filename: str, threshold: float) -> None:
    """
    Saves high opener results to a CSV file.

    Args:
        dataframe (Optional[pd.DataFrame]): The DataFrame containing high opener results.
        filename (str): The name of the output CSV file.
        threshold (float): The percentage threshold used for the analysis.
    """
    if dataframe is not None and not dataframe.empty:
        print(f"\nSaving high opener results to {filename}...")
        dataframe.to_csv(filename, index=False)
        print(f"High opener results saved successfully to {filename}.")
        print(f"Found {len(dataframe)} instances of stocks opening {threshold}% or higher.")
    else:
        print("No high opener results to save.")

if __name__ == "__main__":
    # 1. Get the historical data
    historical_data = get_sp500_top50_data(days=DAYS_OF_DATA)

    if historical_data is not None:
        # 2. Save the data to a CSV file
        save_data_to_csv(historical_data, filename=HISTORICAL_DATA_FILENAME)

        # 3. Find and display stocks with a high opening price
        high_openers_results = find_high_openers(historical_data, threshold=HIGH_OPEN_THRESHOLD_PERCENT)
        
        # 4. Save the high opener results to a separate CSV file
        save_high_openers_to_csv(high_openers_results, filename=HIGH_OPENERS_FILENAME, threshold=HIGH_OPEN_THRESHOLD_PERCENT)