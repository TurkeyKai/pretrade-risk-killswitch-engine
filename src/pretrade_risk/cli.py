"""CLI entrypoint for Pre-Trade Risk Kill-Switch Engine."""

from __future__ import annotations

import argparse
import os
from pretrade_risk.engine import run_demo_session
from pretrade_risk.lm_studio import DEFAULT_LM_STUDIO_URL, DEFAULT_MODEL, query_lm_studio
from pretrade_risk.report import render_html_report


def build_offline_memo(res: dict) -> str:
    return (
        f"[Deterministic Risk Desk Incident Summary]\n"
        f"1. Gateway intercepted {res['rejected_count']} of {res['total_orders']} algorithmic orders "
        f"(fat-finger notional breach, wash-trade self-match, symbol concentration, and post-drawdown freeze).\n"
        f"2. Daily P&L reached ${res['daily_pnl']:,.0f} ({res['daily_pnl']/res['nav']*100:.2f}% NAV), tripping the automated kill switch.\n"
        f"3. Risk-reducing flatten order (ORD-007) safely bypassed the freeze to lower gross leverage to {res['final_gross_leverage']:.2f}x."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Pre-Trade Risk Gateway & Automated Kill-Switch Engine")
    parser.add_argument("--lm-studio", action="store_true")
    parser.add_argument("--lm-studio-url", default=DEFAULT_LM_STUDIO_URL)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--out-html", default="docs/sample_report.html")
    args = parser.parse_args()

    res = run_demo_session()
    fallback = build_offline_memo(res)
    if args.lm_studio:
        ai_memo = query_lm_studio(
            system_prompt="You are a quantitative trading desk Chief Risk Officer reviewing a pre-trade gateway incident log.",
            user_prompt=f"Write a concise 3-point post-incident risk review for: {res}",
            fallback_text=fallback,
            base_url=args.lm_studio_url,
            model=args.model,
        )
    else:
        ai_memo = {"mode": "offline_deterministic", "commentary": fallback}

    os.makedirs(os.path.dirname(args.out_html) or ".", exist_ok=True)
    with open(args.out_html, "w", encoding="utf-8") as f:
        f.write(render_html_report(res, ai_memo))
    print(f"Pre-trade audit complete: {res['approved_count']} approved, {res['rejected_count']} blocked, KillSwitch={res['kill_switch_tripped']}")


if __name__ == "__main__":
    main()
