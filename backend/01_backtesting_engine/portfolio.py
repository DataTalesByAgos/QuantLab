import pandas as pd
import numpy as np

class PortfolioTracker:
    def __init__(self, initial_cash: float = 100000.0, commission: float = 0.001, slippage: float = 0.0005):
        self.initial_cash = initial_cash
        self.commission = commission      # Percent commission (e.g. 0.001 = 0.1%)
        self.slippage = slippage          # Slippage factor (percent of asset price added/subtracted)
        
        self.reset()

    def reset(self):
        self.cash = self.initial_cash
        self.position = 0.0
        self.equity = self.initial_cash
        self.trades = []
        self.history = []

    def execute_signal(self, date: pd.Timestamp, price: float, target_signal: float):
        """
        Executes orders based on target signal (-1, 0, 1).
        Simplifying to 100% allocation or cash.
        """
        current_pos = self.position
        price_adj = price
        
        if target_signal == 1.0 and current_pos <= 0:
            # Close short first if any
            if current_pos < 0:
                self._buy_to_cover(date, price_adj)
            # Go Long
            self._buy_long(date, price_adj)
            
        elif target_signal == -1.0 and current_pos >= 0:
            # Close long first if any
            if current_pos > 0:
                self._sell_long(date, price_adj)
            # Go Short
            self._sell_short(date, price_adj)
            
        elif target_signal == 0.0:
            # Exit all positions
            if current_pos > 0:
                self._sell_long(date, price_adj)
            elif current_pos < 0:
                self._buy_to_cover(date, price_adj)

    def _buy_long(self, date: pd.Timestamp, price: float):
        # Slippage: buying price is slightly higher
        execution_price = price * (1.0 + self.slippage)
        available_cash = self.cash
        
        # Keep small buffer for commission
        shares_to_buy = int(available_cash / (execution_price * (1.0 + self.commission)))
        
        if shares_to_buy > 0:
            cost = shares_to_buy * execution_price
            comm_fee = cost * self.commission
            self.cash -= (cost + comm_fee)
            self.position = shares_to_buy
            self.trades.append({
                'date': date,
                'type': 'BUY_LONG',
                'shares': shares_to_buy,
                'price': execution_price,
                'fee': comm_fee
            })

    def _sell_long(self, date: pd.Timestamp, price: float):
        # Slippage: selling price is slightly lower
        execution_price = price * (1.0 - self.slippage)
        shares_to_sell = self.position
        
        if shares_to_sell > 0:
            revenue = shares_to_sell * execution_price
            comm_fee = revenue * self.commission
            self.cash += (revenue - comm_fee)
            self.position = 0.0
            self.trades.append({
                'date': date,
                'type': 'SELL_LONG',
                'shares': shares_to_sell,
                'price': execution_price,
                'fee': comm_fee
            })

    def _sell_short(self, date: pd.Timestamp, price: float):
        execution_price = price * (1.0 - self.slippage)
        # Allocate similar cash value to short position
        shares_to_short = int(self.cash / (execution_price * (1.0 + self.commission)))
        
        if shares_to_short > 0:
            margin = shares_to_short * execution_price
            comm_fee = margin * self.commission
            self.cash += (margin - comm_fee)
            self.position = -shares_to_short
            self.trades.append({
                'date': date,
                'type': 'SELL_SHORT',
                'shares': shares_to_short,
                'price': execution_price,
                'fee': comm_fee
            })

    def _buy_to_cover(self, date: pd.Timestamp, price: float):
        execution_price = price * (1.0 + self.slippage)
        shares_to_cover = abs(self.position)
        
        if shares_to_cover > 0:
            cost = shares_to_cover * execution_price
            comm_fee = cost * self.commission
            self.cash -= (cost + comm_fee)
            self.position = 0.0
            self.trades.append({
                'date': date,
                'type': 'BUY_COVER',
                'shares': shares_to_cover,
                'price': execution_price,
                'fee': comm_fee
            })

    def update_equity(self, date: pd.Timestamp, current_price: float):
        # Long position: equity = cash + position * price
        # Short position: position is negative, cash was increased by initial short value.
        # So cash + position * price works for both.
        self.equity = self.cash + (self.position * current_price)
        self.history.append({
            'date': date,
            'cash': self.cash,
            'position': self.position,
            'equity': self.equity
        })
