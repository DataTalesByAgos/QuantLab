import pandas as pd
import numpy as np
from .base import BaseStrategy

class SimpleMultiFactor(BaseStrategy):
    """
    Hipotesis:
    Los activos con volumen inusualmente alto combinado con momentum de precio reciente positivo
    exhiben mayor probabilidad de continuar la tendencia debido al flujo institucional. Asimismo,
    el descuento respecto al maximo de 52 semanas actua como proxy de valor relativo.

    Implementacion:
    - Factor 1: Precio relativo a su maximo de 52 semanas.
    - Factor 2: Ratio de volumen (Volumen corto plazo / Volumen largo plazo).
    - Senal: Compra si volumen se incrementa y precio rompe por encima de la media de 50 periodos.

    Limitaciones y Fallos Comunes:
    - Trampas de valor: Activos con alta caida de precio pueden parecer baratos pero continuar bajando.
    - Volumen espurio: Picos de volumen aislados pueden estar vinculados a noticias puntuales o
      earnings, provocando entradas falsas con posterior reversion violenta.
    """
    def __init__(self, val_window: int = 252, vol_window_short: int = 5, vol_window_long: int = 20):
        super().__init__("Simple_MultiFactor")
        self.val_window = val_window
        self.vol_window_short = vol_window_short
        self.vol_window_long = vol_window_long

    def generate_signals(self, data: pd.DataFrame) -> pd.DataFrame:
        df = data.copy()
        
        # Factor calculations
        df['high_52w'] = df['Close'].rolling(window=self.val_window, min_periods=50).max()
        df['value_factor'] = df['Close'] / df['high_52w']
        
        if 'Volume' in df.columns:
            df['volume_sma_short'] = df['Volume'].rolling(window=self.vol_window_short).mean()
            df['volume_sma_long'] = df['Volume'].rolling(window=self.vol_window_long).mean()
            df['volume_factor'] = df['volume_sma_short'] / df['volume_sma_long']
        else:
            df['volume_factor'] = 1.0  # Fallback if no volume data is provided
            
        df['sma_50'] = df['Close'].rolling(window=50).mean()
        
        signals = pd.Series(index=df.index, data=0.0)
        
        # Generate raw signals
        condition_buy = (df['Close'] > df['sma_50']) & (df['volume_factor'] > 1.2) & (df['value_factor'] > 0.8)
        condition_sell = df['Close'] < df['sma_50']
        
        position = 0
        for idx in range(1, len(df)):
            if condition_buy.iloc[idx]:
                position = 1
            elif condition_sell.iloc[idx]:
                position = 0
            signals.iloc[idx] = position
            
        df['signal'] = signals
        return df
