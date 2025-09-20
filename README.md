# NASDAQ Top 50 Stock Analyzer

This project contains a Python script to download, analyze, and report on historical stock data for the top 50 companies in the S&P 500, plus the VIX index.

The primary analysis identifies instances where a stock opened significantly higher (e.g., 3% or more) than its previous day's closing price.

## Features

*   Fetches the last 100 trading days of data for the top 50 S&P 500 stocks and the VIX.
*   Saves the complete historical dataset to `sp500_top50_historical_data.csv`.
*   Analyzes the data to find "high opener" events.
*   Saves the analysis results to `high_openers_results.csv`.

## Installation

1.  Clone the repository:
    ```bash
    git clone https://github.com/your-username/nasdaq50.git
    cd nasdaq50
    ```
2.  It is recommended to use a virtual environment:
    ```bash
    python3 -m venv venv
    source venv/bin/activate
    ```
3.  Install the required packages:
    ```bash
    pip install yfinance pandas
    ```

## Usage

To run the script and generate the CSV reports, simply execute the `nasdaq_data.py` file:

```bash
python nasdaq_data.py
```

The script will print its progress to the console and create/overwrite the two CSV files in the project root.
