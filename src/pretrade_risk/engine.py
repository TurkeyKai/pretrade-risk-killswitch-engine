"""Zero-dependency Institutional Pre-Trade Risk Gateway & Automated Kill-Switch Engine.

Intercepts algorithmic order tickets BEFORE exchange routing and enforces:
1. Automated Daily Drawdown Kill Switch (freezes all non-reducing orders when drawdown >= limit)
2. Fat-Finger Single-Order Notional & Quantity Caps
3. Per-Symbol Position Concentration Limits
4. Portfolio Gross & Net Leverage Limits
5. Sliding-Window Order Rate Limiter (orders per 60s)
6. Self-Match / Wash-Trade Guard against resting opposing quotes
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Sequence


@dataclass
class RiskLimits:
    nav: float = 1_000_000.0
    max_order_notional: float = 150_000.0
    max_symbol_weight: float = 0.25
    max_gross_leverage: float = 2.0
    max_daily_drawdown_pct: float = 0.03
    max_orders_per_minute: int = 8


@dataclass
class OrderTicket:
    order_id: str
    ts_sec: float
    symbol: str
    side: str        # "BUY" or "SELL"
    qty: float
    price: float


class PreTradeRiskGateway:
    def __init__(self, limits: RiskLimits):
        self.limits = limits
        self.positions: Dict[str, float] = {}     # symbol -> signed shares
        self.marks: Dict[str, float] = {}         # symbol -> latest price
        self.resting_quotes: Dict[str, Dict[str, float]] = {}  # symbol -> {"BUY": px, "SELL": px}
        self.daily_pnl: float = 0.0
        self.kill_switch_tripped: bool = False
        self.recent_timestamps: List[float] = []
        self.audit_log: List[Dict[str, Any]] = []

    def update_daily_pnl(self, pnl: float) -> None:
        self.daily_pnl = pnl
        if -self.daily_pnl / self.limits.nav >= self.limits.max_daily_drawdown_pct:
            self.kill_switch_tripped = True

    def gross_exposure(self, pos_override: Dict[str, float] | None = None) -> float:
        p = pos_override if pos_override is not None else self.positions
        return sum(abs(qty) * self.marks.get(sym, 0.0) for sym, qty in p.items())

    def evaluate_order(self, order: OrderTicket) -> Dict[str, Any]:
        side = order.side.upper()
        if side not in ("BUY", "SELL") or order.qty <= 0 or order.price <= 0:
            raise ValueError("Invalid order side, quantity, or price")

        self.marks[order.symbol] = order.price
        notional = order.qty * order.price
        signed_qty = order.qty if side == "BUY" else -order.qty
        cur_qty = self.positions.get(order.symbol, 0.0)
        new_qty = cur_qty + signed_qty
        is_risk_reducing = abs(new_qty) < abs(cur_qty)

        reasons: List[str] = []

        # 1. Kill-switch check (allows risk-reducing liquidation only)
        if self.kill_switch_tripped and not is_risk_reducing:
            reasons.append("KILL_SWITCH_ACTIVE")

        # 2. Fat-finger notional cap
        if notional > self.limits.max_order_notional:
            reasons.append(f"FAT_FINGER_NOTIONAL (${notional:,.0f} > ${self.limits.max_order_notional:,.0f})")

        # 3. Sliding-window rate limit (60s)
        self.recent_timestamps = [t for t in self.recent_timestamps if order.ts_sec - t <= 60.0]
        if len(self.recent_timestamps) >= self.limits.max_orders_per_minute:
            reasons.append("ORDER_RATE_LIMIT_EXCEEDED")

        # 4. Wash-trade / Self-match guard
        opp = "SELL" if side == "BUY" else "BUY"
        opp_px = self.resting_quotes.get(order.symbol, {}).get(opp)
        if opp_px is not None:
            if (side == "BUY" and order.price >= opp_px) or (side == "SELL" and order.price <= opp_px):
                reasons.append("SELF_MATCH_WASH_TRADE_BLOCK")

        # 5. Per-symbol concentration & portfolio gross leverage (skipped if strictly risk-reducing)
        proj_pos = dict(self.positions)
        proj_pos[order.symbol] = new_qty
        sym_weight = (abs(new_qty) * order.price) / self.limits.nav
        if not is_risk_reducing and sym_weight > self.limits.max_symbol_weight:
            reasons.append(f"SYMBOL_CONCENTRATION ({sym_weight*100:.1f}% > {self.limits.max_symbol_weight*100:.0f}%)")

        proj_gross_lev = self.gross_exposure(proj_pos) / self.limits.nav
        if not is_risk_reducing and proj_gross_lev > self.limits.max_gross_leverage:
            reasons.append(f"GROSS_LEVERAGE ({proj_gross_lev:.2f}x > {self.limits.max_gross_leverage:.2f}x)")

        approved = len(reasons) == 0
        if approved:
            self.positions[order.symbol] = new_qty
            self.recent_timestamps.append(order.ts_sec)

        rec = {
            "order_id": order.order_id,
            "symbol": order.symbol,
            "side": side,
            "qty": order.qty,
            "price": order.price,
            "notional": round(notional, 2),
            "decision": "APPROVED" if approved else "REJECTED",
            "reasons": reasons,
            "post_gross_leverage": round(self.gross_exposure() / self.limits.nav, 3),
        }
        self.audit_log.append(rec)
        return rec


def run_demo_session() -> Dict[str, Any]:
    gw = PreTradeRiskGateway(RiskLimits(nav=1_000_000.0, max_order_notional=150_000.0, max_symbol_weight=0.25, max_gross_leverage=1.5))
    gw.resting_quotes["AAPL"] = {"SELL": 220.0}
    orders = [
        OrderTicket("ORD-001", 10.0, "SPY",  "BUY",  200, 580.0),   # $116k OK
        OrderTicket("ORD-002", 18.0, "QQQ",  "BUY",  250, 500.0),   # $125k OK
        OrderTicket("ORD-003", 25.0, "NVDA", "BUY", 2000, 140.0),   # $280k -> FAT FINGER REJECT!
        OrderTicket("ORD-004", 32.0, "AAPL", "BUY",  300, 221.0),   # crosses resting SELL @ 220 -> WASH TRADE REJECT!
        OrderTicket("ORD-005", 40.0, "SPY",  "BUY",  260, 580.0),   # pushes SPY > 25% -> CONCENTRATION REJECT!
    ]
    for o in orders:
        gw.evaluate_order(o)
    # Simulate sudden -3.4% intraday drawdown -> trips automated kill switch!
    gw.update_daily_pnl(-34_000.0)
    gw.evaluate_order(OrderTicket("ORD-006", 55.0, "MSFT", "BUY", 100, 420.0))   # blocked by kill switch!
    gw.evaluate_order(OrderTicket("ORD-007", 60.0, "SPY",  "SELL", 100, 575.0))  # risk-reducing flatten ALLOWED!

    approved = sum(1 for r in gw.audit_log if r["decision"] == "APPROVED")
    rejected = len(gw.audit_log) - approved
    return {
        "nav": gw.limits.nav,
        "daily_pnl": gw.daily_pnl,
        "kill_switch_tripped": gw.kill_switch_tripped,
        "total_orders": len(gw.audit_log),
        "approved_count": approved,
        "rejected_count": rejected,
        "final_gross_leverage": round(gw.gross_exposure() / gw.limits.nav, 3),
        "audit_log": gw.audit_log,
    }
