"""Event-driven backtest of entry/exit rules on historical pump.fun trades.

A strategy = an entry filter on a feature snapshot table (feat_{W}m, SQL WHERE clause)
           + exit rules applied to the real trade-by-trade price path afterwards.

Costs modelled per fill:
  * pump.fun bonding-curve price impact (constant product on virtual reserves)
  * platform fee (fee_bps, each side)
  * network + priority fee per transaction (tx_fee_sol)
  * execution delay: fill at the first trade at least `delay_s` after the signal / exit trigger

Usage:
  python backtest/sim.py --db research.duckdb --strategy backtest/strategies/example.json
"""
import argparse
import json
import math
from dataclasses import dataclass, field

import duckdb

# pump.fun bonding curve: virtual reserves start at 30 SOL / 1,073,000,000 tokens; k is constant.
K_CURVE = 30.0 * 1_073_000_000


def curve_buy(price: float, sol_in: float) -> float:
    """Tokens received for sol_in at current spot price (SOL per token)."""
    vs, vt = math.sqrt(K_CURVE * price), math.sqrt(K_CURVE / price)
    return vt - K_CURVE / (vs + sol_in)


def curve_sell(price: float, tokens: float) -> float:
    """SOL received for selling tokens at current spot price."""
    vs, vt = math.sqrt(K_CURVE * price), math.sqrt(K_CURVE / price)
    return vs - K_CURVE / (vt + tokens)


@dataclass
class Strategy:
    name: str
    window_min: int = 5                      # which feature snapshot to use
    entry_where: str = "true"                # SQL filter on feat_{W}m
    size_sol: float = 0.1                    # SOL per position
    max_open: int = 5
    take_profits: list = field(default_factory=lambda: [[2.0, 0.5], [4.0, 1.0]])  # [mult, fraction of remaining]
    stop_loss: float = 0.6                   # exit all if price <= entry * stop_loss
    trailing: float | None = 0.5             # after first TP, exit if price <= peak * trailing
    max_hold_min: int = 120
    exit_on_dev_sell: bool = True
    delay_s: int = 3
    fee_bps: float = 125                     # pump.fun bonding curve: 1.25% per trade (checked Dec 2026); PumpSwap tiers 1.25%->0.30%, so this is conservative after graduation
    tx_fee_sol: float = 0.0005


def load_strategy(path: str) -> Strategy:
    return Strategy(**json.load(open(path)))


def simulate_token(con, s: Strategy, mint: str, dts, creator: str):
    """Returns a trade record dict or None if no fill."""
    rows = con.execute("""
        select ts, price_sol, wallet, side, usd / nullif(sol,0) sol_usd from trades
        where mint = ? and ts >= ? + to_seconds(?) and ts <= ? + to_seconds(?)
        order by ts, slot""", [mint, dts, s.delay_s, dts, s.delay_s + s.max_hold_min * 60]).fetchall()
    if not rows:
        return None
    fee = s.fee_bps / 10_000
    ts0, p0, *_ = rows[0]
    sol_usd = next((r[4] for r in rows if r[4]), None)
    tokens = curve_buy(p0, s.size_sol * (1 - fee))
    entry_price_eff = s.size_sol / tokens
    held, proceeds, txs = tokens, 0.0, 1
    tp_i, peak, trail_on, exit_reason = 0, p0, False, "time"
    pending = None  # (reason, fraction) waiting for delay

    def sell(price, qty):
        return curve_sell(price, qty) * (1 - fee)

    last_ts = ts0
    for ts, p, wallet, side, _ in rows[1:]:
        last_ts = ts
        if pending and (ts - pending[2]).total_seconds() >= s.delay_s:
            reason, frac, _ = pending
            qty = held * frac
            proceeds += sell(p, qty); held -= qty; txs += 1; pending = None
            if held <= 1e-9:
                exit_reason = reason
                break
        if pending:
            continue
        peak = max(peak, p)
        m = p / p0
        if s.exit_on_dev_sell and wallet == creator and side == "sell":
            pending = ("dev_sell", 1.0, ts); continue
        if m <= s.stop_loss:
            pending = ("stop", 1.0, ts); continue
        if trail_on and s.trailing and p <= peak * s.trailing:
            pending = ("trail", 1.0, ts); continue
        if tp_i < len(s.take_profits) and m >= s.take_profits[tp_i][0]:
            frac = s.take_profits[tp_i][1]
            tp_i += 1; trail_on = True
            pending = (f"tp{tp_i}", frac, ts); continue
    if held > 1e-9:  # time exit at last seen price
        proceeds += sell(rows[-1][1], held); txs += 1
    cost = s.size_sol + txs * s.tx_fee_sol
    pnl = proceeds - cost
    return dict(mint=mint, entry_ts=ts0, exit_ts=last_ts, entry_price=p0, entry_price_eff=entry_price_eff,
                pnl_sol=pnl, ret=pnl / cost, exit_reason=exit_reason, sol_usd=sol_usd)


def run(db: str, s: Strategy, start=None, end=None, bankroll_usd=100.0):
    con = duckdb.connect(db, read_only=True)
    where = s.entry_where
    if start: where += f" and created_ts >= '{start}'"
    if end: where += f" and created_ts < '{end}'"
    cands = con.execute(f"select mint, dts, creator from feat_{s.window_min}m where {where} order by dts").fetchall()

    open_until, results = [], []
    for mint, dts, creator in cands:
        open_until = [t for t in open_until if t > dts]
        if len(open_until) >= s.max_open:
            continue  # capital is busy: skip, like a real bot would
        r = simulate_token(con, s, mint, dts, creator)
        if r:
            results.append(r); open_until.append(r["exit_ts"])
    return summarize(s, results, bankroll_usd), results


def summarize(s, res, bankroll_usd):
    if not res:
        return {"strategy": s.name, "trades": 0}
    rets = sorted(r["ret"] for r in res)
    wins = [r for r in rets if r > 0]
    gross_win = sum(r["pnl_sol"] for r in res if r["pnl_sol"] > 0)
    gross_loss = -sum(r["pnl_sol"] for r in res if r["pnl_sol"] < 0)
    # equity curve in SOL, positions sized in SOL; USD converted at each trade's SOL price
    eq, peak, mdd = 0.0, 0.0, 0.0
    for r in sorted(res, key=lambda r: r["exit_ts"]):
        eq += r["pnl_sol"] * (r["sol_usd"] or 0)
        peak = max(peak, eq); mdd = max(mdd, peak - eq)
    reasons = {}
    for r in res: reasons[r["exit_reason"]] = reasons.get(r["exit_reason"], 0) + 1
    return {
        "strategy": s.name, "trades": len(res),
        "win_rate": round(len(wins) / len(res), 3),
        "avg_ret_per_trade": round(sum(rets) / len(rets), 4),
        "median_ret": round(rets[len(rets) // 2], 4),
        "profit_factor": round(gross_win / gross_loss, 2) if gross_loss else None,
        "pnl_usd": round(eq, 2), "max_drawdown_usd": round(mdd, 2),
        "pnl_pct_of_bankroll": round(100 * eq / bankroll_usd, 1),
        "exit_reasons": reasons,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="research.duckdb")
    ap.add_argument("--strategy", required=True)
    ap.add_argument("--start"); ap.add_argument("--end")
    a = ap.parse_args()
    summary, _ = run(a.db, load_strategy(a.strategy), a.start, a.end)
    print(json.dumps(summary, indent=2, default=str))
