"""Judge a strategy against the fixed gates in docs/GATES.md.

Runs the strategy separately on each TRAIN and TEST window, then the stress tests
(10 s delay, fees +50%), and prints PASS/FAIL per gate using TEST windows only.

Usage:
  python backtest/evaluate.py --db research.duckdb --strategy backtest/strategies/x.json
"""
import argparse
import dataclasses
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from sim import load_strategy, run  # noqa: E402

TRAIN = [("2025-07-07", "2025-07-21"), ("2025-10-01", "2025-10-15"),
         ("2026-01-01", "2026-01-15"), ("2026-02-01", "2026-02-15")]
TEST = [("2026-06-08", "2026-06-22"), ("2026-08-10", "2026-08-24"), ("2026-11-16", "2026-11-30")]
LATEST = TEST[-1]


def run_windows(db, s, windows):
    out, all_trades = {}, []
    for a, b in windows:
        summ, trades = run(db, s, a, b)
        out[f"{a}..{b}"] = summ
        all_trades += trades
    return out, all_trades


def usd(trades):
    return sum(t["pnl_sol"] * (t["sol_usd"] or 0) for t in trades)


def gates(db, s):
    train, _ = run_windows(db, s, TRAIN)
    test, tt = run_windows(db, s, TEST)
    n = len(tt)
    avg = sum(t["ret"] for t in tt) / n if n else 0
    pos_windows = sum(1 for w in test.values() if w.get("pnl_usd", 0) > 0)
    latest_ok = test[f"{LATEST[0]}..{LATEST[1]}"].get("pnl_usd", 0) > 0
    top5_removed = usd(sorted(tt, key=lambda t: t["pnl_sol"], reverse=True)[5:])
    mdd = max((w.get("max_drawdown_usd", 0) for w in test.values()), default=0)
    _, slow = run_windows(db, dataclasses.replace(s, delay_s=10), TEST)
    _, pricey = run_windows(db, dataclasses.replace(s, fee_bps=s.fee_bps * 1.5), TEST)
    g = {
        "sample_size >= 300": n >= 300,
        "avg_ret_per_trade >= 10%": avg >= 0.10,
        "positive in >= 2 conditions + latest": pos_windows >= 2 and latest_ok,
        "positive without top 5 trades": top5_removed > 0,
        "max drawdown <= $50": mdd <= 50,
        "positive with 10s delay": usd(slow) > 0,
        "positive with fees +50%": usd(pricey) > 0,
    }
    return {"train": train, "test": test, "test_trades": n, "test_avg_ret": round(avg, 4),
            "gates": {k: "PASS" if v else "FAIL" for k, v in g.items()},
            "verdict": "PASS" if all(g.values()) else "FAIL"}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="research.duckdb")
    ap.add_argument("--strategy", required=True)
    a = ap.parse_args()
    print(json.dumps(gates(a.db, load_strategy(a.strategy)), indent=2, default=str))
