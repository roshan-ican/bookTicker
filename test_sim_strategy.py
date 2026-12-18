from contextlib import redirect_stdout
from io import StringIO
import unittest
from unittest.mock import patch

from metrics import MetricsTracker
from sim import MarketMakerSim
from strategy import SimpleQuoter


class MarketMakerSimTests(unittest.TestCase):
    def test_buy_fill_updates_inventory_fees_and_mark_to_market_pnl(self):
        sim = MarketMakerSim(maker_fee_bps=2)
        sim.update_quotes(buy_price=100, sell_price=104, size=0.01)

        fills = sim.check_fills(market_bid=98, market_ask=99)

        self.assertEqual([order.side for order in fills], ["BUY"])
        self.assertAlmostEqual(sim.inventory, 0.01)
        self.assertAlmostEqual(sim.fees_paid, 0.0002)
        self.assertAlmostEqual(sim.mark_to_market_pnl(100), -0.0002)
        self.assertEqual(sim.trades, 1)

    def test_each_order_fills_only_once_until_quotes_are_updated(self):
        sim = MarketMakerSim(maker_fee_bps=0)
        sim.update_quotes(buy_price=100, sell_price=110, size=0.01)

        self.assertEqual(len(sim.check_fills(market_bid=98, market_ask=99)), 1)
        self.assertEqual(sim.check_fills(market_bid=98, market_ask=99), [])
        self.assertEqual(sim.trades, 1)

    def test_sell_fill_updates_inventory_cash_and_fees(self):
        sim = MarketMakerSim(maker_fee_bps=2)
        sim.update_quotes(buy_price=96, sell_price=100, size=0.01)

        fills = sim.check_fills(market_bid=101, market_ask=102)

        self.assertEqual([order.side for order in fills], ["SELL"])
        self.assertAlmostEqual(sim.inventory, -0.01)
        self.assertAlmostEqual(sim.cash, 0.9998)
        self.assertAlmostEqual(sim.fees_paid, 0.0002)
        self.assertAlmostEqual(sim.mark_to_market_pnl(100), -0.0002)

    def test_negative_fee_models_a_maker_rebate(self):
        sim = MarketMakerSim(maker_fee_bps=-0.5)
        sim.update_quotes(buy_price=100, sell_price=104, size=0.01)

        sim.check_fills(market_bid=98, market_ask=99)

        self.assertAlmostEqual(sim.fees_paid, -0.00005)
        self.assertAlmostEqual(sim.mark_to_market_pnl(100), 0.00005)


class SimpleQuoterTests(unittest.TestCase):
    def test_positive_inventory_shifts_quotes_down_and_short_shifts_them_up(self):
        quoter = SimpleQuoter(half_spread=1.5, skew_factor=0.5, order_size=0.01)

        flat_quotes = quoter.get_quotes(99, 101, inventory=0)
        long_quotes = quoter.get_quotes(99, 101, inventory=0.01)
        short_quotes = quoter.get_quotes(99, 101, inventory=-0.01)

        self.assertEqual(flat_quotes, (98.5, 101.5))
        self.assertEqual(long_quotes, (98.0, 101.0))
        self.assertEqual(short_quotes, (99.0, 102.0))

    def test_l1_imbalance_shifts_quotes_toward_bid_or_ask_pressure(self):
        quoter = SimpleQuoter(
            half_spread=5.0,
            skew_factor=0.5,
            order_size=0.01,
            imbalance_alpha=1.0,
        )

        bid_heavy_quotes = quoter.get_quotes(99, 101, 0, bid_qty=3, ask_qty=1)
        ask_heavy_quotes = quoter.get_quotes(99, 101, 0, bid_qty=1, ask_qty=3)

        self.assertEqual(bid_heavy_quotes, (95.5, 105.5))
        self.assertEqual(ask_heavy_quotes, (94.5, 104.5))

    def test_imbalance_defaults_preserve_existing_quote_behavior(self):
        quoter = SimpleQuoter(half_spread=1.5)

        self.assertEqual(quoter.get_quotes(99, 101, 0), (98.5, 101.5))
        self.assertEqual(
            quoter.get_quotes(99, 101, 0, bid_qty=0, ask_qty=0),
            (98.5, 101.5),
        )


class MetricsTrackerTests(unittest.TestCase):
    def test_markouts_use_fill_side_and_mid_after_horizon(self):
        with patch("metrics.monotonic", side_effect=[100, 100, 100, 101]):
            metrics = MetricsTracker(horizons=(1,))
            metrics.record_fill("BUY", fill_price=100, current_inventory=0.01)
            metrics.record_fill("SELL", fill_price=100, current_inventory=0)

            metrics.update(mid_price=101)

        self.assertEqual(metrics.markouts_bps[1], [100.0, -100.0])
        self.assertEqual(len(metrics.pending[1]), 0)

    def test_summary_reports_pnl_attribution_and_unavailable_markouts(self):
        sim = MarketMakerSim(maker_fee_bps=2)
        sim.update_quotes(buy_price=100, sell_price=104, size=0.01)
        sim.check_fills(market_bid=98, market_ask=99)
        metrics = MetricsTracker(horizons=(1,))
        output = StringIO()

        with redirect_stdout(output):
            metrics.print_summary(sim, last_mid=100)

        report = output.getvalue()
        self.assertIn("Gross PnL (0 fee)", report)
        self.assertIn("Maker Fees / Rebates", report)
        self.assertIn("Net PnL", report)
        self.assertIn("1s Markout", report)
        self.assertIn("N/A (n=0)", report)


if __name__ == "__main__":
    unittest.main()
