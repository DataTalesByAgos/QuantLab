import time
import logging
import random
from typing import Dict

# Structured logging for the live simulation
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler("paper_trading.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("QuantLabLive")

class PaperTradingSimulator:
    """
    Simulates live execution on a real-time price feed.
    """
    def __init__(self, ticker: str, initial_balance: float = 10000.0):
        self.ticker = ticker
        self.balance = initial_balance
        self.positions: Dict[str, int] = {ticker: 0}
        self.last_price = 100.0

    def get_realtime_price(self) -> float:
        # Mocking a real-time price feed step
        change_pct = random.normalvariate(0, 0.002)
        self.last_price *= (1 + change_pct)
        return round(self.last_price, 2)

    def submit_order(self, order_type: str, qty: int):
        price = self.get_realtime_price()
        cost = price * qty
        
        if order_type.upper() == 'BUY':
            if self.balance >= cost:
                self.balance -= cost
                self.positions[self.ticker] += qty
                logger.info(f"ORDER EXECUTION | BUY {qty} {self.ticker} @ ${price:.2f} | Cost: ${cost:.2f} | Balance: ${self.balance:.2f}")
            else:
                logger.warning(f"ORDER REJECTED | Insufficient balance to BUY {qty} {self.ticker} @ ${price:.2f}")
        elif order_type.upper() == 'SELL':
            if self.positions[self.ticker] >= qty:
                self.balance += cost
                self.positions[self.ticker] -= qty
                logger.info(f"ORDER EXECUTION | SELL {qty} {self.ticker} @ ${price:.2f} | Revenue: ${cost:.2f} | Balance: ${self.balance:.2f}")
            else:
                logger.warning(f"ORDER REJECTED | Insufficient position size to SELL {qty} {self.ticker}")

    def run_tick(self):
        price = self.get_realtime_price()
        logger.info(f"TICK | {self.ticker}: ${price:.2f} | Portfolio Value: ${self.balance + (self.positions[self.ticker] * price):.2f}")
