import io
import json
import unittest
from unittest.mock import patch

from pretrade_risk.engine import OrderTicket, PreTradeRiskGateway, RiskLimits, run_demo_session
from pretrade_risk.lm_studio import query_lm_studio
from pretrade_risk.report import render_html_report


class TestPreTradeRisk(unittest.TestCase):
    def test_fat_finger_order_rejected(self):
        gw = PreTradeRiskGateway(RiskLimits(max_order_notional=100_000.0))
        res = gw.evaluate_order(OrderTicket("1", 1.0, "NVDA", "BUY", 1000, 150.0))
        self.assertEqual(res["decision"], "REJECTED")
        self.assertTrue(any("FAT_FINGER" in r for r in res["reasons"]))

    def test_wash_trade_self_match_blocked(self):
        gw = PreTradeRiskGateway(RiskLimits())
        gw.resting_quotes["AAPL"] = {"SELL": 200.0}
        res = gw.evaluate_order(OrderTicket("2", 1.0, "AAPL", "BUY", 100, 200.5))
        self.assertEqual(res["decision"], "REJECTED")
        self.assertIn("SELF_MATCH_WASH_TRADE_BLOCK", res["reasons"])

    def test_kill_switch_blocks_new_risk_but_allows_flatten(self):
        gw = PreTradeRiskGateway(RiskLimits(nav=1_000_000.0, max_daily_drawdown_pct=0.02))
        gw.evaluate_order(OrderTicket("1", 1.0, "SPY", "BUY", 100, 500.0))
        gw.update_daily_pnl(-25_000.0)
        self.assertTrue(gw.kill_switch_tripped)
        r_new = gw.evaluate_order(OrderTicket("2", 5.0, "QQQ", "BUY", 50, 400.0))
        r_flat = gw.evaluate_order(OrderTicket("3", 6.0, "SPY", "SELL", 100, 500.0))
        self.assertEqual(r_new["decision"], "REJECTED")
        self.assertEqual(r_flat["decision"], "APPROVED")

    def test_rate_limiter_blocks_burst_orders(self):
        gw = PreTradeRiskGateway(RiskLimits(max_orders_per_minute=2))
        self.assertEqual(gw.evaluate_order(OrderTicket("1", 1.0, "A", "BUY", 10, 100.0))["decision"], "APPROVED")
        self.assertEqual(gw.evaluate_order(OrderTicket("2", 2.0, "B", "BUY", 10, 100.0))["decision"], "APPROVED")
        r3 = gw.evaluate_order(OrderTicket("3", 3.0, "C", "BUY", 10, 100.0))
        self.assertEqual(r3["decision"], "REJECTED")
        self.assertIn("ORDER_RATE_LIMIT_EXCEEDED", r3["reasons"])

    def test_symbol_concentration_cap_enforced(self):
        gw = PreTradeRiskGateway(RiskLimits(nav=100_000.0, max_order_notional=50_000.0, max_symbol_weight=0.20))
        res = gw.evaluate_order(OrderTicket("1", 1.0, "SPY", "BUY", 50, 500.0))  # $25k > 20%
        self.assertEqual(res["decision"], "REJECTED")

    def test_invalid_order_raises(self):
        gw = PreTradeRiskGateway(RiskLimits())
        with self.assertRaises(ValueError):
            gw.evaluate_order(OrderTicket("1", 1.0, "SPY", "HOLD", 10, 100.0))

    def test_lm_studio_live_mocked_http(self):
        fake = {"model": "llama3", "choices": [{"message": {"content": "Kill switch functioned properly; audit strategy limits."}}]}
        class _Resp(io.BytesIO):
            def __enter__(self): return self
            def __exit__(self, *a): pass
        with patch("urllib.request.urlopen", return_value=_Resp(json.dumps(fake).encode("utf-8"))):
            res = query_lm_studio("sys", "usr", "fallback")
        self.assertEqual(res["mode"], "lm_studio_live")
        self.assertIn("Kill switch", res["commentary"])

    def test_offline_fallback_and_html_report(self):
        with patch("urllib.request.urlopen", side_effect=OSError("offline")):
            ai = query_lm_studio("sys", "usr", "Offline CRO incident review")
        html = render_html_report(run_demo_session(), ai)
        self.assertIn("<svg", html)
        self.assertIn("Offline CRO incident review", html)


if __name__ == "__main__":
    unittest.main()
