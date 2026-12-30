# Pre-Trade Risk Gateway & Kill-Switch Engine (`pretrade-risk-killswitch-engine`)

> **Zero-dependency algorithmic trading safety gateway** inspired by institutional pre-trade risk engines: intercepts orders before routing to enforce **fat-finger notional limits**, **symbol concentration caps**, **gross leverage ceilings**, **sliding-window rate throttling**, **self-match wash-trade prevention**, and an **automated daily drawdown kill switch** (which freezes new risk while still allowing risk-reducing exits) + optional **local LM Studio** CRO incident review.
>
> **零依赖量化交易事前风控网关与自动熔断引擎**：在订单发出前拦截检查肥手指金额上限、单票集中度、总杠杆倍数、60 秒发单频控、对敲自成交防线以及日内回撤自动熔断开关（熔断后仍允许减仓平仓），并支持本地 **LM Studio** 自动生成风控事件复盘报告。

---

## Quick Start / 快速上手
```bash
PYTHONPATH=src python3 -m pretrade_risk.cli --out-html docs/sample_report.html
# With local LM Studio CRO review:
PYTHONPATH=src python3 -m pretrade_risk.cli --lm-studio --lm-studio-url http://localhost:1234/v1
# Run tests (8/8):
PYTHONPATH=src python3 -m unittest discover -s tests -v
```
