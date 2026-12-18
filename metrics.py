from collections import deque
from dataclasses import dataclass
from time import monotonic
from typing import Literal

from sim import MarketMakerSim


@dataclass
class PendingMarkout:
    eval_time: float
    horizon: int
    side_sign: int
    fill_price: float


class MetricsTracker:
    def __init__(self, horizons: tuple[int, ...] = (1, 5, 10)):
        if any(horizon <= 0 for horizon in horizons):
            raise ValueError("horizons must contain only positive seconds")

        self.horizons = horizons
        self.pending: dict[int, deque[PendingMarkout]] = {
            horizon: deque() for horizon in horizons
        }
        self.markouts_bps: dict[int, list[float]] = {
            horizon: [] for horizon in horizons
        }
        self.max_abs_inventory: float = 0.0
        self.start_time = monotonic()

    def record_fill(
        self,
        side: Literal["BUY", "SELL"],
        fill_price: float,
        current_inventory: float,
    ) -> None:
        if fill_price <= 0:
            raise ValueError("fill_price must be positive")

        now = monotonic()
        side_sign = 1 if side == "BUY" else -1
        self.max_abs_inventory = max(self.max_abs_inventory, abs(current_inventory))

        for horizon in self.horizons:
            self.pending[horizon].append(
                PendingMarkout(
                    eval_time=now + horizon,
                    horizon=horizon,
                    side_sign=side_sign,
                    fill_price=fill_price,
                )
            )

    def update(self, mid_price: float) -> None:
        now = monotonic()
        for horizon in self.horizons:
            queue = self.pending[horizon]
            while queue and now >= queue[0].eval_time:
                item = queue.popleft()
                markout = (
                    item.side_sign
                    * (mid_price - item.fill_price)
                    / item.fill_price
                    * 10_000
                )
                self.markouts_bps[horizon].append(markout)

    def print_summary(self, sim: MarketMakerSim, last_mid: float) -> None:
        elapsed = monotonic() - self.start_time
        net_pnl = sim.mark_to_market_pnl(last_mid)
        gross_pnl = net_pnl + sim.fees_paid
        inventory_value = sim.inventory * last_mid
        gross_cash_flow = sim.cash + sim.fees_paid
        pending_count = sum(len(queue) for queue in self.pending.values())

        print("\n" + "=" * 50)
        print(f"SESSION SUMMARY ({elapsed:.1f}s)")
        print("=" * 50)
        print(f"Total Trades          : {sim.trades}")
        print(
            f"Final Inventory       : {sim.inventory:+.4f} BTC "
            f"(Max |Inv|: {self.max_abs_inventory:.4f})"
        )
        print(f"Gross Cash Flow       : ${gross_cash_flow:+.4f}")
        print(f"Inventory Mark        : ${inventory_value:+.4f}")
        print(f"Gross PnL (0 fee)     : ${gross_pnl:+.4f}")
        print(
            f"Maker Fees / Rebates  : ${sim.fees_paid:+.4f} "
            f"({sim.maker_fee * 10_000:+.1f} bps)"
        )
        print(f"Net PnL               : ${net_pnl:+.4f}")
        print("-" * 50)
        print("Average Markouts (Adverse Selection):")
        for horizon in self.horizons:
            values = self.markouts_bps[horizon]
            if values:
                average = sum(values) / len(values)
                print(
                    f"  {horizon:>2}s Markout       : "
                    f"{average:+.3f} bps (n={len(values)})"
                )
            else:
                print(f"  {horizon:>2}s Markout       : N/A (n=0)")
        if pending_count:
            print(f"Markouts still pending : {pending_count}")
        print("=" * 50)
