from dataclasses import dataclass
import math
from typing import Literal


@dataclass
class Order:
    side: Literal["BUY", "SELL"]
    price: float
    size: float
    filled: bool = False


class MarketMakerSim:
    def __init__(self, maker_fee_bps: float = 2.0):
        if not math.isfinite(maker_fee_bps):
            raise ValueError("maker_fee_bps must be finite")

        self.inventory: float = 0.0
        self.cash: float = 0.0
        self.fees_paid: float = 0.0
        self.maker_fee = maker_fee_bps / 10_000
        self.buy_order: Order | None = None
        self.sell_order: Order | None = None
        self.trades: int = 0

    def update_quotes(self, buy_price: float, sell_price: float, size: float) -> None:
        if size <= 0:
            raise ValueError("size must be positive")

        self.buy_order = Order("BUY", buy_price, size)
        self.sell_order = Order("SELL", sell_price, size)

    def check_fills(self, market_bid: float, market_ask: float) -> list[Order]:
        fills: list[Order] = []

        if self.buy_order and not self.buy_order.filled:
            if market_ask < self.buy_order.price:
                self.buy_order.filled = True
                cost = self.buy_order.price * self.buy_order.size
                fee = cost * self.maker_fee
                self.inventory += self.buy_order.size
                self.cash -= cost + fee
                self.fees_paid += fee
                self.trades += 1
                fills.append(self.buy_order)

        if self.sell_order and not self.sell_order.filled:
            if market_bid > self.sell_order.price:
                self.sell_order.filled = True
                proceeds = self.sell_order.price * self.sell_order.size
                fee = proceeds * self.maker_fee
                self.inventory -= self.sell_order.size
                self.cash += proceeds - fee
                self.fees_paid += fee
                self.trades += 1
                fills.append(self.sell_order)

        return fills

    def mark_to_market_pnl(self, mid_price: float) -> float:
        return self.cash + self.inventory * mid_price
