# BTCUSDT Perpetual Market-Making Simulator

An async Python prototype that streams Binance USDⓈ-M Futures top-of-book ticks, simulates passive quotes with inventory and L1 order-book imbalance adjustments, and tracks 1s, 5s, and 10s post-fill markouts.

> Paper simulation only. This project does not send orders to an exchange.

## Components

- `feed.py` connects to Binance's public `@bookTicker` stream over IPv4 and runs the simulation.
- `strategy.py` quotes around a reservation price adjusted for inventory and normalized bid/ask size imbalance.
- `sim.py` models cross-through fills, inventory, cash flow, maker fees, and rebates.
- `metrics.py` tracks markouts and reports PnL attribution when the process exits.
- `test_sim_strategy.py` tests fills, fees/rebates, quote skew, and markout timing.

The L1 imbalance is `(bid_qty - ask_qty) / (bid_qty + ask_qty)`. The default `imbalance_alpha=0.0` preserves the quoter's prior behavior. The live feed currently uses a `$5.00` half-spread and `imbalance_alpha=1.0`.

## Sample Runs

Both samples used a simulated maker fee of `+2.0 bps`. They were separate live-market-data runs, not a controlled backtest.

| Metric | V1: $1.50 half-spread, no imbalance | V2: $5.00 half-spread, L1 imbalance |
|---|---:|---:|
| Duration | 310 s | 310 s |
| Trades | 28 | 0 |
| Max absolute inventory | 0.030 BTC | 0.000 BTC |
| Gross PnL | -$1.3075 | $0.0000 |
| Fees | $2.5136 | $0.0000 |
| Net PnL | -$3.8211 | $0.0000 |
| 1s / 5s / 10s markout | -0.734 / -1.264 / -1.650 bps | N/A / N/A / N/A |

V1's negative average markouts indicate adverse selection in this run. V2 made no simulated fills during its sample window, so its zero PnL is not evidence that the revised quoting logic is more profitable, and there are no markouts to compare. The wider spread reduced fill frequency; a longer or repeated controlled comparison would be needed to evaluate fill quality.

## Simulator Limitations

- Fills require the market to trade through a quote (`market_ask < buy_price` or `market_bid > sell_price`) and are booked at the quote price. This does not model queue priority or actual passive executions.
- The simulator assumes immediate quote replacement and does not model network or matching-engine latency.
- Fee rates are configured assumptions, not verified account-specific exchange fees.
- Results from these short samples are illustrative only and are not a profitability claim.

## Run

Python 3.10 or later is required.

```powershell
python -m pip install -r requirements.txt
python -m unittest -v
python feed.py
```

Press Ctrl+C to print the session summary.
