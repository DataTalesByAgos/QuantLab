import pandas as pd
import numpy as np
from .base import BaseStrategy

class BollingerMeanReversion(BaseStrategy):
    """
    Hipotesis:
    Los precios de los activos financieros tienden a fluctuar alrededor de su media historica.
    Desviaciones extremas (medidas por Bollinger Bands o Z-score) representan condiciones de
    sobrecompra o sobreventa y tienden a corregir hacia la media en el corto plazo.

    Implementacion:
    - Senal de Compra (1): Precio de Cierre cruza por debajo de la banda inferior.
    - Senal de Venta (-1): Precio de Cierre cruza por encima de la banda superior.
    - Cierre de posicion (0): Precio cruza la media movil (SMA 20).

    Limitaciones y Fallos Comunes:
    - Regimen de tendencia: En mercados fuertemente tendenciales (bull o bear markets prolongados),
      el precio puede 'caminar por la banda' de Bollinger causando perdidas acumuladas severas.
    - Liquidez y Slippage: La reversión suele requerir entradas rapidas en momentos de alta volatilidad,
      donde el slippage real degrada severamente el retorno esperado.
    - Riesgo de cola: No cuenta con stop loss dinamico intrinseco.
    """
    def __init__(self, window: int = 20, num_std: float = 2.0):
        super().__init__("Bollinger_Mean_Reversion")
        self.window = window
        self.num_std = num_std

    def generate_signals(self, data: pd.DataFrame) -> pd.DataFrame:
        df = data.copy()
        
        # Ensure indicator columns exist or calculate them
        if 'sma_20' not in df.columns:
            df['sma_20'] = df['Close'].rolling(window=self.window).mean()
            std = df['Close'].rolling(window=self.window).std()
            df['bb_upper'] = df['sma_20'] + (std * self.num_std)
            df['bb_lower'] = df['sma_20'] - (std * self.num_std)

        signals = pd.Series(index=df.index, data=0.0)
        position = 0  # Current market status: 1 = Long, -1 = Short, 0 = Cash
        
        for idx in range(1, len(df)):
            close_prev = df['Close'].iloc[idx-1]
            close_curr = df['Close'].iloc[idx]
            bb_upper = df['bb_upper'].iloc[idx]
            bb_lower = df['bb_lower'].iloc[idx]
            sma = df['sma_20'].iloc[idx]
            
            if pd.isna(sma) or pd.isna(bb_upper) or pd.isna(bb_lower):
                continue
                
            if position == 0:
                if close_curr < bb_lower:
                    position = 1
                elif close_curr > bb_upper:
                    position = -1
            elif position == 1:
                # Long exit rule
                if close_curr >= sma:
                    position = 0
            elif position == -1:
                # Short exit rule
                if close_curr <= sma:
                    position = 0
                    
            signals.iloc[idx] = position
            
        df['signal'] = signals
        return df
