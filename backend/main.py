import os
import sys
import importlib.util
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional

# ---------------------------------------------------------------------------
# Package loader — directories named with a numeric prefix (e.g. "03_data_pipeline")
# are not valid Python identifiers, so we register each one under a clean alias
# via importlib before doing any normal imports.
# ---------------------------------------------------------------------------
def _register_package(alias: str, dirname: str) -> None:
    """Mount a numerically-prefixed directory as an importable Python package."""
    backend_dir = os.path.dirname(os.path.abspath(__file__))
    dir_path    = os.path.join(backend_dir, dirname)
    init_path   = os.path.join(dir_path, "__init__.py")

    spec = importlib.util.spec_from_file_location(
        alias,
        init_path,
        submodule_search_locations=[dir_path],
    )
    pkg = importlib.util.module_from_spec(spec)
    pkg.__path__    = [dir_path]   # needed for sub-module discovery
    pkg.__package__ = alias
    sys.modules[alias] = pkg
    spec.loader.exec_module(pkg)

_register_package("backtesting_engine", "01_backtesting_engine")
_register_package("strategies",         "02_strategies")
_register_package("data_pipeline",      "03_data_pipeline")
_register_package("risk_metrics",       "05_risk_metrics")
_register_package("live_or_paper",      "06_live_or_paper")

from data_pipeline.downloader      import DataDownloader
from data_pipeline.processor       import DataProcessor
from strategies.mean_reversion     import BollingerMeanReversion
from strategies.momentum           import EMAMomentum
from strategies.pairs_trading      import PairsTradingStrategy
from strategies.simple_factors     import SimpleMultiFactor
from backtesting_engine.engine     import BacktestEngine
from risk_metrics.metrics          import RiskMetrics
from live_or_paper.simulator       import PaperTradingSimulator

app = FastAPI(title="QuantLab Backend API")

# Enable CORS for frontend connection
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Shared live simulator state
live_simulator = PaperTradingSimulator(ticker="KO", initial_balance=50000.0)

@app.get("/api/ping")
def ping():
    return {"status": "alive"}

@app.get("/api/backtest")
def run_backtest(
    strategy: str = "mean_reversion",
    tickers: List[str] = Query(default=["KO", "PEP"]),
    start_date: str = "2014-01-01",
    end_date: str = "2023-12-31",
    commission: float = 0.001,
    slippage: float = 0.0005
):
    try:
        downloader = DataDownloader(cache_dir="backend/data")
        raw_data = downloader.fetch_data(tickers, start=start_date, end=end_date)
        
        # Instantiate strategy
        if strategy == "mean_reversion":
            strat = BollingerMeanReversion(window=20, num_std=2.0)
            # Slices KO
            ko_cols = [c for c in raw_data.columns if c.startswith("KO_")]
            if len(ko_cols) > 0:
                asset_data = raw_data[ko_cols].copy()
                asset_data.columns = [c.replace("KO_", "") for c in asset_data.columns]
            else:
                asset_data = raw_data.copy()
        elif strategy == "momentum":
            strat = EMAMomentum(fast_span=9, slow_span=21)
            ko_cols = [c for c in raw_data.columns if c.startswith("KO_")]
            if len(ko_cols) > 0:
                asset_data = raw_data[ko_cols].copy()
                asset_data.columns = [c.replace("KO_", "") for c in asset_data.columns]
            else:
                asset_data = raw_data.copy()
        elif strategy == "pairs_trading":
            strat = PairsTradingStrategy(entry_threshold=2.0, exit_threshold=0.5, window=60)
            # Pairs trading needs BOTH tickers; ensure they are downloaded
            tickers = ["KO", "PEP"]
            raw_data = downloader.fetch_data(tickers, start=start_date, end=end_date)
            asset_data = pd.DataFrame(index=raw_data.index)
            asset_data['A']     = raw_data['KO_Close']
            asset_data['B']     = raw_data['PEP_Close']
            asset_data['Close'] = raw_data['KO_Close']  # Engine prices positions using KO
        elif strategy == "simple_factors":
            strat = SimpleMultiFactor(val_window=252, vol_window_short=5, vol_window_long=20)
            ko_cols = [c for c in raw_data.columns if c.startswith("KO_")]
            if len(ko_cols) > 0:
                asset_data = raw_data[ko_cols].copy()
                asset_data.columns = [c.replace("KO_", "") for c in asset_data.columns]
            else:
                asset_data = raw_data.copy()
        else:
            raise HTTPException(status_code=400, detail="Invalid strategy requested")

        # Process Indicators
        processed_data = DataProcessor.clean_data(asset_data)
        processed_data = DataProcessor.add_technical_indicators(processed_data)

        # Run Backtest
        engine = BacktestEngine(initial_cash=100000.0, commission=commission, slippage=slippage)
        result = engine.run(processed_data, strat)
        
        history = result['history']
        trades = result['trades']
        
        # Calculate stats
        returns = history['equity'].pct_change().dropna()
        sharpe = RiskMetrics.calculate_sharpe_ratio(returns)
        sortino = RiskMetrics.calculate_sortino_ratio(returns)
        max_dd, max_dd_len = RiskMetrics.calculate_max_drawdown(history['equity'])
        vol = RiskMetrics.calculate_volatility(returns)
        trade_metrics = RiskMetrics.calculate_trade_metrics(trades)
        
        formatted_trades = []
        if not trades.empty:
            for _, row in trades.iterrows():
                formatted_trades.append({
                    'date': row['date'].strftime('%Y-%m-%d'),
                    'type': row['type'],
                    'shares': int(row['shares']),
                    'price': round(float(row['price']), 2),
                    'fee': round(float(row['fee']), 2)
                })

        return {
            'stats': {
                'return_pct': round(((result['final_equity']/result['initial_cash'])-1)*100, 2),
                'sharpe': round(sharpe, 2),
                'sortino': round(sortino, 2),
                'max_dd_pct': round(max_dd * 100, 2),
                'max_dd_duration': int(max_dd_len),
                'volatility_pct': round(vol * 100, 2),
                'total_trades': len(trades),
                'initial_cash': result['initial_cash'],
                'final_equity': round(result['final_equity'], 2),
                'profit_factor':     trade_metrics['profit_factor'],
                'expectancy':        trade_metrics['expectancy'],
                'rrr':               trade_metrics['rrr'],
                'win_rate':          trade_metrics['win_rate'],
                'avg_win':           trade_metrics['avg_win'],
                'avg_loss':          trade_metrics['avg_loss'],
                'total_round_trips': trade_metrics['total_round_trips'],
                'kelly_pct':         trade_metrics['kelly_pct'],
            },
            'history': {
                'dates': history.index.strftime('%Y-%m-%d').tolist(),
                'equity': history['equity'].round(2).tolist(),
                'cash': history['cash'].round(2).tolist()
            },
            'trades': formatted_trades
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/live/tick")
def get_live_tick():
    try:
        live_simulator.run_tick()
        price = live_simulator.last_price
        portfolio_val = live_simulator.balance + (live_simulator.positions[live_simulator.ticker] * price)
        return {
            'ticker': live_simulator.ticker,
            'price': round(price, 2),
            'balance': round(live_simulator.balance, 2),
            'positions': live_simulator.positions[live_simulator.ticker],
            'portfolio_value': round(portfolio_val, 2)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/live/order")
def execute_live_order(type: str, qty: int):
    try:
        if type.upper() not in ['BUY', 'SELL']:
            raise HTTPException(status_code=400, detail="Order type must be BUY or SELL")
        live_simulator.submit_order(type, qty)
        price = live_simulator.last_price
        portfolio_val = live_simulator.balance + (live_simulator.positions[live_simulator.ticker] * price)
        return {
            'status': 'Executed',
            'balance': round(live_simulator.balance, 2),
            'positions': live_simulator.positions[live_simulator.ticker],
            'portfolio_value': round(portfolio_val, 2)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/live/logs")
def get_live_logs():
    try:
        log_path = "paper_trading.log"
        if not os.path.exists(log_path):
            return []
        with open(log_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        return [line.strip() for line in lines[-100:]] # Return last 100 log lines
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
