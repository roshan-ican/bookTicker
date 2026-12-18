import asyncio
import json
import socket
import websockets

from sim import MarketMakerSim
from metrics import MetricsTracker
from strategy import SimpleQuoter

URL = "wss://fstream.binance.com/public/ws/btcusdt@bookTicker"


async def run_bot():
    sim = MarketMakerSim(maker_fee_bps=2.0)
    quoter = SimpleQuoter(
        half_spread=5.0,
        skew_factor=0.5,
        order_size=0.01,
        imbalance_alpha=1.0,
    )
    metrics = MetricsTracker(horizons=(1, 5, 10))
    last_mid: float | None = None

    try:
        async with websockets.connect(
            URL,
            family=socket.AF_INET,
            open_timeout=20,
        ) as ws:
            print("Connected to Binance BTCUSDT perpetual stream. Press Ctrl+C for summary.")
            while True:
                msg = json.loads(await ws.recv())
                bid = float(msg["b"])
                ask = float(msg["a"])
                bid_qty = float(msg["B"])
                ask_qty = float(msg["A"])
                last_mid = (bid + ask) / 2

                metrics.update(last_mid)

                fills = sim.check_fills(bid, ask)
                for fill in fills:
                    metrics.record_fill(fill.side, fill.price, sim.inventory)
                    pnl = sim.mark_to_market_pnl(last_mid)
                    print(
                        f"[FILL] {fill.side} {fill.size} @ {fill.price:,.2f} | "
                        f"Inv: {sim.inventory:+.3f} BTC | Net PnL: ${pnl:+.4f} | "
                        f"Trades: {sim.trades}"
                    )

                buy_price, sell_price = quoter.get_quotes(
                    bid,
                    ask,
                    sim.inventory,
                    bid_qty,
                    ask_qty,
                )
                sim.update_quotes(buy_price, sell_price, quoter.order_size)
    finally:
        if last_mid is not None:
            metrics.print_summary(sim, last_mid)


if __name__ == "__main__":
    try:
        asyncio.run(run_bot())
    except KeyboardInterrupt:
        pass
