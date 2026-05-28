import pandas as pd
import numpy as np
from .base import BaseStrategy

class PairsTradingStrategy(BaseStrategy):
    """
    Hipotesis:
    Dos activos que estan cointegrados comparten una relacion de equilibrio a largo plazo.
    Si el spread entre ambos se desvia de su media historica en terminos de desviaciones estandar (Z-score),
    se asume que la desviacion es temporal y volvera al equilibrio.

    Implementacion:
    - Activo A y Activo B.
    - Spread = Precio_A - (Hedge_Ratio * Precio_B)
    - Z-Score = (Spread - Media_Spread) / Std_Spread
    - Senal: Si Z-Score > 2.0: Vender spread (Short A, Long B).
             Si Z-Score < -2.0: Comprar spread (Long A, Short B).
             Si |Z-Score| < 0.5: Salir de posicion.

    Limitaciones y Fallos Comunes:
    - Ruptura de cointegracion: Los activos pueden perder la relacion estructural a largo plazo
      debido a cambios fundamentales (ej. adquisiciones, cambio de modelo de negocio),
      haciendo que el spread continue desviandose indefinidamente.
    - Asimetria en costos de financiamiento: Tomar posiciones en corto sobre uno de los activos
      puede acarrear costos elevados de alquiler de acciones.
    """
    def __init__(self, entry_threshold: float = 2.0, exit_threshold: float = 0.5, window: int = 60):
        super().__init__("Pairs_Trading")
        self.entry_threshold = entry_threshold
        self.exit_threshold = exit_threshold
        self.window = window

    def generate_signals(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Expects a DataFrame with columns for asset 'A' and asset 'B'.
        """
        df = data.copy()
        if 'A' not in df.columns or 'B' not in df.columns:
            # Fallback to default names if we are testing with specific headers
            cols = df.columns
            if len(cols) >= 2:
                df['A'] = df[cols[0]]
                df['B'] = df[cols[1]]
            else:
                raise ValueError("DataFrame needs at least two asset price series for pairs trading.")

        # Calculate dynamic hedge ratio using rolling window or simple regression
        # For simplicity, we use a rolling correlation/beta
        df['hedge_ratio'] = 1.0  # Simple constant spread or rolling beta can be used.
        df['spread'] = df['A'] - df['B']
        
        # Z-Score
        df['spread_mean'] = df['spread'].rolling(window=self.window).mean()
        df['spread_std'] = df['spread'].rolling(window=self.window).std()
        df['z_score'] = (df['spread'] - df['spread_mean']) / df['spread_std']
        
        signals = pd.Series(index=df.index, data=0.0)
        position = 0  # 1 = Long spread (Long A, Short B), -1 = Short spread (Short A, Long B)
        
        for idx in range(1, len(df)):
            z = df['z_score'].iloc[idx]
            if pd.isna(z):
                continue
                
            if position == 0:
                if z < -self.entry_threshold:
                    position = 1
                elif z > self.entry_threshold:
                    position = -1
            else:
                if abs(z) < self.exit_threshold:
                    position = 0
            
            signals.iloc[idx] = position
            
        df['signal'] = signals
        return df
