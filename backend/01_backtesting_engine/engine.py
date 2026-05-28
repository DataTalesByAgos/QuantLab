import pandas as pd
from .portfolio import PortfolioTracker

class BacktestEngine:
    def __init__(self, initial_cash: float = 100000.0, commission: float = 0.001, slippage: float = 0.0005):
        self.initial_cash = initial_cash
        self.commission = commission
        self.slippage = slippage

    def run(self, data: pd.DataFrame, strategy) -> dict:
        """
        Runs the backtest on the provided historical pricing data.
        data must contain at least 'Close' and the signals already generated.
        """
        # Ensure signals are generated
        if 'signal' not in data.columns:
            data = strategy.generate_signals(data)
            
        tracker = PortfolioTracker(
            initial_cash=self.initial_cash,
            commission=self.commission,
            slippage=self.slippage
        )
        
        for idx in range(len(data)):
            date = data.index[idx]
            price = data['Close'].iloc[idx]
            target_signal = data['signal'].iloc[idx]
            
            tracker.execute_signal(date, price, target_signal)
            tracker.update_equity(date, price)
            
        history_df = pd.DataFrame(tracker.history).set_index('date')
        trades_df = pd.DataFrame(tracker.trades)
        
        return {
            'history': history_df,
            'trades': trades_df,
            'initial_cash': self.initial_cash,
            'final_equity': tracker.equity,
            'commission_rate': self.commission,
            'slippage_rate': self.slippage
        }
