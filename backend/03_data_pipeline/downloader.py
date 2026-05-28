import os
import pandas as pd
import yfinance as yf
from typing import List, Union

# Set yfinance timezone cache to local directory to prevent global SQLite conflicts
try:
    yf.set_tz_cache_location("data/.yf_cache")
except AttributeError:
    pass

class DataDownloader:
    def __init__(self, cache_dir: str = "data"):
        self.cache_dir = cache_dir
        if not os.path.exists(cache_dir):
            os.makedirs(cache_dir)

    def fetch_data(self, tickers: Union[str, List[str]], start: str, end: str, force_download: bool = False) -> pd.DataFrame:
        if isinstance(tickers, str):
            tickers = [tickers]
            
        tickers = sorted(tickers)
        cache_filename = f"{'_'.join(tickers)}_{start}_{end}.csv"
        cache_path = os.path.join(self.cache_dir, cache_filename)

        if os.path.exists(cache_path) and not force_download:
            df = pd.read_csv(cache_path, index_col=0, parse_dates=True)
            return df

        try:
            dfs = []
            for ticker in tickers:
                t_df = yf.download(ticker, start=start, end=end, progress=False)
                if t_df.empty:
                    raise ValueError(f"No data returned for ticker {ticker}")
                
                # Flatten MultiIndex if yfinance returns it
                if isinstance(t_df.columns, pd.MultiIndex):
                    # Usually levels are (Metric, Ticker) or (Ticker, Metric)
                    # We want just the metric name (e.g. 'Close')
                    t_df.columns = [col[0] if col[0] != ticker else col[1] for col in t_df.columns]
                
                # Rename columns to ticker_metric (e.g. KO_Close)
                t_df.columns = [f"{ticker}_{col}" for col in t_df.columns]
                dfs.append(t_df)
                
            if len(tickers) > 1:
                df = pd.concat(dfs, axis=1)
            else:
                df = dfs[0]
                
            df.to_csv(cache_path)
            return df
        except Exception as e:
            raise RuntimeError(f"Error fetching data: {e}")
