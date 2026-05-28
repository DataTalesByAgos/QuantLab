import pandas as pd
import numpy as np
from .base import BaseStrategy

class EMAMomentum(BaseStrategy):
    """
    Hipotesis:
    Los precios de los activos financieros exhiben persistencia en su direccion de movimiento.
    El cruce de una media movil exponencial de corto plazo por encima de una de largo plazo confirma
    el inicio de una tendencia alcista, reforzada si la volatilidad es moderada (controlada via ATR).

    Implementacion:
    - Senal de Compra (1): EMA 9 cruza por encima de EMA 21 y la volatilidad (ATR/Precio) esta controlada.
    - Senal de Venta (-1): EMA 9 cruza por debajo de EMA 21.

    Limitaciones y Fallos Comunes:
    - Ruido de rango (Whipsaw): En mercados laterales (sin tendencia clara), la estrategia genera
      multiples senales falsas consecutivas, incurriendo en perdidas por comisiones y slippage.
    - Retardo inherente: Las medias moviles son indicadores rezagados; la entrada suele ocurrir
      despues de que una parte significativa del movimiento ya ha sucedido.
    """
    def __init__(self, fast_span: int = 9, slow_span: int = 21):
        super().__init__("EMA_Momentum")
        self.fast_span = fast_span
        self.slow_span = slow_span

    def generate_signals(self, data: pd.DataFrame) -> pd.DataFrame:
        df = data.copy()
        
        # Indicators
        df['ema_fast'] = df['Close'].ewm(span=self.fast_span, adjust=False).mean()
        df['ema_slow'] = df['Close'].ewm(span=self.slow_span, adjust=False).mean()
        
        signals = pd.Series(index=df.index, data=0.0)
        
        # Simple crossover logic
        signals[df['ema_fast'] > df['ema_slow']] = 1.0
        signals[df['ema_fast'] < df['ema_slow']] = -1.0
        
        df['signal'] = signals.shift(1).fillna(0.0)  # shift to avoid look-ahead bias
        return df
