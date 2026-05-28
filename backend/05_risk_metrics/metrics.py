import numpy as np
import pandas as pd

class RiskMetrics:
    @staticmethod
    def calculate_sharpe_ratio(returns: pd.Series, risk_free_rate: float = 0.0, periods_per_year: int = 252) -> float:
        excess_returns = returns - (risk_free_rate / periods_per_year)
        mean_excess = excess_returns.mean()
        std_returns = excess_returns.std()
        if std_returns == 0 or np.isnan(std_returns):
            return 0.0
        return (mean_excess / std_returns) * np.sqrt(periods_per_year)

    @staticmethod
    def calculate_sortino_ratio(returns: pd.Series, risk_free_rate: float = 0.0, periods_per_year: int = 252) -> float:
        excess_returns = returns - (risk_free_rate / periods_per_year)
        downside_returns = excess_returns[excess_returns < 0]
        downside_std = downside_returns.std()
        if downside_std == 0 or np.isnan(downside_std):
            return 0.0
        return (excess_returns.mean() / downside_std) * np.sqrt(periods_per_year)

    @staticmethod
    def calculate_max_drawdown(equity_curve: pd.Series) -> tuple:
        if len(equity_curve) < 2:
            return 0.0, 0
        running_max = equity_curve.cummax()
        drawdown = (equity_curve - running_max) / running_max
        max_dd = drawdown.min()
        is_in_drawdown = drawdown < 0
        drawdown_periods = (~is_in_drawdown).cumsum()
        duration = is_in_drawdown.groupby(drawdown_periods).sum()
        max_duration = duration.max() if not duration.empty else 0
        return float(max_dd), int(max_duration)

    @staticmethod
    def calculate_volatility(returns: pd.Series, periods_per_year: int = 252) -> float:
        return float(returns.std() * np.sqrt(periods_per_year))

    @staticmethod
    def kelly_criterion(win_rate: float, win_loss_ratio: float, fraction: float = 1.0) -> float:
        if win_loss_ratio <= 0:
            return 0.0
        f = win_rate - ((1.0 - win_rate) / win_loss_ratio)
        return max(0.0, f * fraction)

    @staticmethod
    def calculate_trade_metrics(trades: pd.DataFrame) -> dict:
        """
        Pairs entry/exit trades into round-trips and computes:
          - Profit Factor  = Gross Profit / Gross Loss        (> 1 = profitable)
          - Expectancy     = (win_rate * avg_win) - (loss_rate * avg_loss)  [$ per trade]
          - RRR            = avg_win / avg_loss               (reward-to-risk)
          - Win Rate       = % of round-trips that were profitable
          - Kelly %        = optimal position-size fraction (half-Kelly recommended)

        Pairs handled:
          BUY_LONG   -> SELL_LONG   (long round-trip)
          SELL_SHORT -> BUY_COVER   (short round-trip)
        """
        _empty = {
            'profit_factor': 0.0, 'expectancy': 0.0, 'rrr': 0.0,
            'win_rate': 0.0, 'avg_win': 0.0, 'avg_loss': 0.0,
            'total_round_trips': 0, 'kelly_pct': 0.0
        }

        if trades.empty or len(trades) < 2:
            return _empty

        pnls = []
        rows = trades.reset_index(drop=True)
        i = 0

        ENTRIES = {'BUY_LONG', 'SELL_SHORT'}
        EXIT_OF  = {'BUY_LONG': 'SELL_LONG', 'SELL_SHORT': 'BUY_COVER'}

        while i < len(rows):
            entry = rows.iloc[i]
            if entry['type'] not in ENTRIES:
                i += 1          # skip orphan exit records
                continue

            expected_exit = EXIT_OF[entry['type']]

            # Search forward for the matching exit
            j = i + 1
            while j < len(rows) and rows.iloc[j]['type'] != expected_exit:
                j += 1

            if j >= len(rows):
                i += 1          # no matching exit found
                continue

            exit_ = rows.iloc[j]

            if entry['type'] == 'BUY_LONG':
                cost    = entry['shares'] * entry['price'] + entry['fee']
                revenue = exit_['shares'] * exit_['price'] - exit_['fee']
            else:  # SELL_SHORT → BUY_COVER
                revenue = entry['shares'] * entry['price'] - entry['fee']
                cost    = exit_['shares'] * exit_['price'] + exit_['fee']

            pnls.append(revenue - cost)
            i = j + 1   # advance past the exit trade

        if not pnls:
            return _empty

        wins   = [p for p in pnls if p > 0]
        losses = [p for p in pnls if p <= 0]
        total  = len(pnls)

        win_rate  = len(wins) / total
        loss_rate = len(losses) / total

        avg_win  = (sum(wins)  / len(wins))         if wins   else 0.0
        avg_loss = (abs(sum(losses)) / len(losses))  if losses else 0.0

        gross_profit  = sum(wins)
        gross_loss    = abs(sum(losses))

        profit_factor = round(gross_profit / gross_loss, 2) if gross_loss > 0 else 999.0
        expectancy    = round((win_rate * avg_win) - (loss_rate * avg_loss), 2)
        rrr           = round(avg_win / avg_loss, 2)         if avg_loss > 0 else 999.0
        kelly         = RiskMetrics.kelly_criterion(win_rate, rrr)

        return {
            'profit_factor':     profit_factor,
            'expectancy':        expectancy,
            'rrr':               rrr,
            'win_rate':          round(win_rate * 100, 1),
            'avg_win':           round(avg_win, 2),
            'avg_loss':          round(avg_loss, 2),
            'total_round_trips': total,
            'kelly_pct':         round(kelly * 100, 1),
        }
