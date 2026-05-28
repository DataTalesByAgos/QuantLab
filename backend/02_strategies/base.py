from abc import ABC, abstractmethod
import pandas as pd

class BaseStrategy(ABC):
    def __init__(self, name: str):
        self.name = name

    @abstractmethod
    def generate_signals(self, data: pd.DataFrame) -> pd.DataFrame:
        """
        Generates trade signals.
        Returns a DataFrame containing original data plus:
        - 'signal': 1 for buy/long, -1 for sell/short, 0 for neutral.
        """
        pass
