"""Warm editorial SVG HTML report generator for Pre-Trade Risk Kill-Switch Engine."""

from __future__ import annotations

from typing import Any, Dict

SHELL = '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="UTF-8" />\n<meta name="viewport" content="width=device-width, initial-scale=1.0" />\n<title>{title}</title>\n<style>\n  :root {{\n    --bg: #fbf7f0;\n    --card: #fffdf8;\n    --ink: #241f1a;\n    --muted: #6c6258;\n    --accent: #b85d2b;\n    --accent2: #2d6a4f;\n    --border: #e6dccf;\n  }}\n  * {{ box-sizing: border-box; }}\n  body {{\n    margin: 0; padding: 32px 18px;\n    background: var(--bg); color: var(--ink);\n    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Georgia, serif;\n    line-height: 1.6;\n  }}\n  .wrap {{ max-width: 980px; margin: 0 auto; }}\n  header {{ border-bottom: 2px solid var(--border); padding-bottom: 18px; margin-bottom: 24px; }}\n  .eyebrow {{ text-transform: uppercase; letter-spacing: 0.12em; font-size: 12px; color: var(--accent); font-weight: 700; }}\n  h1 {{ margin: 6px 0 8px; font-size: 30px; }}\n  .sub {{ color: var(--muted); margin: 0; font-size: 15px; }}\n  .kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(195px, 1fr)); gap: 14px; margin: 22px 0; }}\n  .kpi {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 16px 18px; }}\n  .kpi .lbl {{ font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.06em; }}\n  .kpi .val {{ font-size: 24px; font-weight: 700; margin-top: 4px; color: var(--ink); }}\n  .kpi .note {{ font-size: 12px; color: var(--accent2); margin-top: 2px; }}\n  .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 22px; margin-bottom: 20px; }}\n  h2 {{ margin: 0 0 12px; font-size: 19px; color: var(--accent); }}\n  table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}\n  th, td {{ text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--border); }}\n  th {{ color: var(--muted); font-size: 12px; text-transform: uppercase; }}\n  .memo {{ white-space: pre-wrap; background: #f6efe4; padding: 16px; border-left: 4px solid var(--accent); border-radius: 8px; font-size: 14px; }}\n  footer {{ text-align: center; color: var(--muted); font-size: 12px; margin-top: 28px; }}\n</style>\n</head>\n<body>\n<div class="wrap">\n  <header>\n    <div class="eyebrow">{eyebrow}</div>\n    <h1>{title}</h1>\n    <p class="sub">{subtitle}</p>\n  </header>\n  <section class="kpis">{kpi_html}</section>\n  {body_html}\n  <footer>Generated with zero-dependency Python · Kai Teng (TurkeyKai) Quantitative &amp; Actuarial Portfolio</footer>\n</div>\n</body>\n</html>\n'


def build_decision_svg(audit_log: list[dict]) -> str:
    w, h = 860, 210
    pad_l, pad_b = 45, 36
    max_n = max(r["notional"] for r in audit_log) or 1.0
    bw = (w - pad_l - 20) / max(1, len(audit_log))
    parts = [f'<line x1="{pad_l}" y1="{h-pad_b}" x2="{w-15}" y2="{h-pad_b}" stroke="#cbbba7" stroke-width="1.5"/>']
    for i, r in enumerate(audit_log):
        bh = (r["notional"] / max_n) * 130.0
        x = pad_l + i * bw + 10
        y = h - pad_b - bh
        col = "#2d6a4f" if r["decision"] == "APPROVED" else "#c04b2d"
        parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw-20:.1f}" height="{bh:.1f}" rx="5" fill="{col}"/>')
        parts.append(f'<text x="{x+(bw-20)/2:.1f}" y="{y-6:.1f}" text-anchor="middle" font-size="10" font-weight="700" fill="{col}">{r["decision"][:3]}</text>')
        parts.append(f'<text x="{x+(bw-20)/2:.1f}" y="{h-14}" text-anchor="middle" font-size="10" fill="#6c6258">{r["order_id"]} ({r["symbol"]})</text>')
    return f'<svg viewBox="0 0 {w} {h}" width="100%" style="background:#f9f4eb;border-radius:10px">' + "".join(parts) + "</svg>"


def render_html_report(res: Dict[str, Any], ai_memo: Dict[str, Any]) -> str:
    kpis = [
        ("Orders Audited", f"{res['total_orders']}", f"{res['approved_count']} Approved / {res['rejected_count']} Blocked"),
        ("Kill Switch", "TRIPPED" if res["kill_switch_tripped"] else "ARMED", f"Daily P&L: ${res['daily_pnl']:,.0f}"),
        ("Final Gross Leverage", f"{res['final_gross_leverage']:.2f}x", f"NAV ${res['nav']:,.0f}"),
        ("Risk-Reducing Exit", "ALLOWED", "Flatten orders bypass freeze"),
    ]
    kpi_html = "".join(
        f'<div class="kpi"><div class="lbl">{a}</div><div class="val">{b}</div><div class="note">{c}</div></div>'
        for a, b, c in kpis
    )
    rows = "".join(
        f"<tr><td>{r['order_id']}</td><td><b>{r['symbol']}</b></td><td>{r['side']}</td><td>${r['notional']:,.0f}</td><td><b>{r['decision']}</b></td><td>{', '.join(r['reasons']) or 'All checks passed'}</td></tr>"
        for r in res["audit_log"]
    )
    body = f"""
  <div class="card">
    <h2>Pre-Trade Gateway Interception Log (Green = Approved, Red = Blocked)</h2>
    {build_decision_svg(res["audit_log"])}
  </div>
  <div class="card">
    <h2>Order-by-Order Risk Control Decisions</h2>
    <table>
      <tr><th>Order ID</th><th>Symbol</th><th>Side</th><th>Notional</th><th>Decision</th><th>Triggered Controls</th></tr>
      {rows}
    </table>
  </div>
  <div class="card">
    <h2>Local LM Studio Risk Officer Incident Review ({ai_memo['mode']})</h2>
    <div class="memo">{ai_memo['commentary']}</div>
  </div>
"""
    return SHELL.format(
        eyebrow="Algorithmic Trading Infrastructure · Pre-Trade Risk &amp; Kill Switch",
        title="Pre-Trade Risk Gateway &amp; Kill-Switch Audit Report",
        subtitle="Enforcing fat-finger caps, wash-trade blocks, concentration limits, rate throttles, and drawdown kill switches.",
        kpi_html=kpi_html,
        body_html=body,
    )
