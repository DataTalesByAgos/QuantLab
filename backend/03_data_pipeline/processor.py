import pandas as pd
import numpy as np

class DataProcessor:
    @staticmethod
    def clean_data(df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df = df.ffill().bfill()
        return df

    @staticmethod
    def add_technical_indicators(df: pd.DataFrame, ticker: str = None) -> pd.DataFrame:
        df = df.copy()
        
        # If multi-index (multiple tickers), handle a single ticker slice
        close_col = 'Close'
        high_col = 'High'
        low_col = 'Low'
        
        if ticker and isinstance(df.columns, pd.MultiIndex):
            sub_df = df[ticker].copy()
        else:
            sub_df = df.copy()

        # Returns
        sub_df['returns'] = sub_df[close_col].pct_change()
        sub_df['log_returns'] = np.log(sub_df[close_col] / sub_df[close_col].shift(1))
        
        # Moving Averages
        sub_df['sma_20'] = sub_df[close_col].rolling(window=20).mean()
        sub_df['sma_50'] = sub_df[close_col].rolling(window=50).mean()
        sub_df['ema_20'] = sub_df[close_col].ewm(span=20, adjust=False).mean()
        
        # Volatility
        sub_df['realized_vol_20'] = sub_df['returns'].rolling(window=20).std() * np.sqrt(252)
        
        # Bollinger Bands
        rolling_std = sub_df[close_col].rolling(window=20).std()
        sub_df['bb_upper'] = sub_df['sma_20'] + (rolling_std * 2)
        sub_df['bb_lower'] = sub_df['sma_20'] - (rolling_std * 2)
        
        # ATR (Average True Range)
        if high_col in sub_df.columns and low_col in sub_df.columns:
            high_low = sub_df[high_col] - sub_df[low_col]
            high_close = np.abs(sub_df[high_col] - sub_df[close_col].shift(1))
            low_close = np.abs(sub_df[low_col] - sub_df[close_col].shift(1))
            
            tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
            sub_df['atr_14'] = tr.rolling(window=14).mean()
            
        return sub_df
