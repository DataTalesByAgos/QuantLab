import os
import sys
import importlib
import pandas as pd

# Dynamic imports due to directory naming restrictions starting with digits
data_downloader_mod = importlib.import_module("03_data_pipeline.downloader")
DataDownloader = data_downloader_mod.DataDownloader

data_processor_mod = importlib.import_module("03_data_pipeline.processor")
DataProcessor = data_processor_mod.DataProcessor

mean_reversion_mod = importlib.import_module("02_strategies.mean_reversion")
BollingerMeanReversion = mean_reversion_mod.BollingerMeanReversion

engine_mod = importlib.import_module("01_backtesting_engine.engine")
BacktestEngine = engine_mod.BacktestEngine

risk_metrics_mod = importlib.import_module("05_risk_metrics.metrics")
RiskMetrics = risk_metrics_mod.RiskMetrics

simulator_mod = importlib.import_module("06_live_or_paper.simulator")
PaperTradingSimulator = simulator_mod.PaperTradingSimulator

def main():
    print("=========================================")
    print("      QUANTLAB PIPELINE INITIALIZATION    ")
    print("=========================================\n")

    # 1. Download & Process Data
    downloader = DataDownloader(cache_dir="data")
    tickers = ["KO", "PEP"]
    start_date = "2021-01-01"
    end_date = "2023-12-31"
    
    print(f"[*] Descargando datos historicos para: {tickers}...")
    raw_data = downloader.fetch_data(tickers, start=start_date, end=end_date)
    
    # Process for KO individually to test Mean Reversion
    print("[*] Ejecutando limpieza y feature engineering para KO...")
    ko_cols = [c for c in raw_data.columns if c.startswith("KO_")]
    if len(ko_cols) > 0:
        ko_data = raw_data[ko_cols].copy()
        ko_data.columns = [c.replace("KO_", "") for c in ko_data.columns]
    else:
        ko_data = raw_data.copy()
        
    ko_processed = DataProcessor.clean_data(ko_data)
    ko_processed = DataProcessor.add_technical_indicators(ko_processed)
    
    # 2. Backtest Bollinger Mean Reversion on KO
    print("\n[*] Ejecutando backtesting para Bollinger Mean Reversion (KO)...")
    strategy_mr = BollingerMeanReversion(window=20, num_std=2.0)
    engine = BacktestEngine(initial_cash=100000.0, commission=0.001, slippage=0.0005)
    
    result = engine.run(ko_processed, strategy_mr)
    history = result['history']
    trades = result['trades']
    
    # calculate performance stats
    returns = history['equity'].pct_change().dropna()
    sharpe = RiskMetrics.calculate_sharpe_ratio(returns)
    sortino = RiskMetrics.calculate_sortino_ratio(returns)
    max_dd, max_dd_len = RiskMetrics.calculate_max_drawdown(history['equity'])
    vol = RiskMetrics.calculate_volatility(returns)
    
    print("\n=========================================")
    print("   ESTADISTICAS BOLLINGER MEAN REVERSION ")
    print("=========================================")
    print(f"Capital Inicial:      ${result['initial_cash']:.2f}")
    print(f"Capital Final:        ${result['final_equity']:.2f}")
    print(f"Retorno Total:        {((result['final_equity']/result['initial_cash'])-1)*100:.2f}%")
    print(f"Volatilidad (Anual):   {vol*100:.2f}%")
    print(f"Sharpe Ratio:         {sharpe:.2f}")
    print(f"Sortino Ratio:        {sortino:.2f}")
    print(f"Max Drawdown:         {max_dd*100:.2f}% (duracion: {max_dd_len} dias)")
    print(f"Numero de trades:     {len(trades)}")
    print("=========================================\n")

    # 3. Simulate Paper Trading Live Feed Tick
    print("[*] Iniciando sesion corta de simulacion Paper Trading para KO...")
    sim = PaperTradingSimulator(ticker="KO", initial_balance=50000.0)
    for _ in range(5):
        sim.run_tick()
        # Mock strategy decision
        if _ == 2:
            sim.submit_order("BUY", 100)
        elif _ == 4:
            sim.submit_order("SELL", 100)
            
    print("\n[+] Proceso completado exitosamente.")

if __name__ == "__main__":
    main()
