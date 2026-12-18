class SimpleQuoter:
    def __init__(
        self,
        half_spread: float = 1.5,
        skew_factor: float = 0.5,
        order_size: float = 0.01,
        imbalance_alpha: float = 0.0,
    ):
        if half_spread < 0:
            raise ValueError("half_spread must be non-negative")
        if order_size <= 0:
            raise ValueError("order_size must be positive")

        self.half_spread = half_spread
        self.skew_factor = skew_factor
        self.order_size = order_size
        self.imbalance_alpha = imbalance_alpha

    def get_quotes(
        self,
        bid: float,
        ask: float,
        inventory: float,
        bid_qty: float = 0.0,
        ask_qty: float = 0.0,
    ) -> tuple[float, float]:
        mid = (bid + ask) / 2
        total_qty = bid_qty + ask_qty
        imbalance = (bid_qty - ask_qty) / total_qty if total_qty > 0 else 0.0
        skew = (inventory / self.order_size) * self.skew_factor
        reservation_price = mid + imbalance * self.imbalance_alpha - skew

        buy_price = round(reservation_price - self.half_spread, 2)
        sell_price = round(reservation_price + self.half_spread, 2)
        return buy_price, sell_price
