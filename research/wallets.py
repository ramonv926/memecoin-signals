"""Wallet track records, scored from a FOLLOWER's point of view, with no lookahead.

For every wallet's first buy of a token (within the first 30 min after launch) we measure what someone
copying it `delay_s` seconds later would have seen over the next hour (max multiple, multiple at 1h).
That outcome only becomes "known" at resolved_ts = buy_ts + 1h. A token decided at time D may only use
wallet history whose resolved_ts <= D (ASOF join), so the score never peeks into the future.

Adds to feat_{W}m: early-buyer quality columns.
Usage:
  python research/wallets.py --db research.duckdb --minutes 2 5 15 30 --delay 3
"""
import argparse

import duckdb


def build_history(con, delay_s: int):
    # minute bars per token: enough resolution for 1h follower outcomes, far cheaper than tick joins
    con.sql("""
    create or replace table bars as
    select mint, time_bucket(interval 1 minute, ts) m, max(price_sol) hi, arg_max(price_sol, ts) close
    from trades group by 1,2""")
    con.sql(f"""
    create or replace table wallet_buys as
    with fb as (
      select t.wallet, t.mint, min(t.ts) buy_ts
      from trades t join launches l using (mint)
      where t.side='buy' and t.ts <= l.created_ts + interval 30 minute and t.wallet <> l.creator
      group by 1,2
    ),
    entry as (   -- follower fills at the first trade >= buy_ts + delay (ASOF join, no per-row subquery)
      select fb.wallet, fb.mint, fb.buy_ts, t.price_sol entry_price
      from fb asof join (select mint, ts, price_sol from trades) t
        on fb.mint = t.mint and t.ts >= fb.buy_ts + interval {delay_s} second
    )
    select e.wallet, e.mint, e.buy_ts, e.buy_ts + interval 1 hour resolved_ts,
      max(b.hi) / e.entry_price max_mult_1h,
      arg_max(b.close, b.m) / e.entry_price mult_1h
    from entry e join bars b on b.mint=e.mint and b.m >= time_bucket(interval 1 minute, e.buy_ts)
                             and b.m <= e.buy_ts + interval 1 hour
    where e.entry_price > 0
    group by e.wallet, e.mint, e.buy_ts, e.entry_price""")
    # cumulative record per wallet, ordered by when each outcome became known
    con.sql("""
    create or replace table wallet_hist as
    select wallet, resolved_ts,
      count(*)          over w n_prior,
      sum((max_mult_1h >= 2)::int) over w hits2x,
      sum(ln(greatest(mult_1h, 0.01))) over w sum_log_mult
    from wallet_buys
    window w as (partition by wallet order by resolved_ts rows between unbounded preceding and current row)""")


WALLET_COLS = ["buyers_with_history", "smart_buyers", "positive_ev_buyers", "avg_buyer_hit_rate", "avg_buyer_log_mult"]


def add_features(con, W: int):
    cols = [r[0] for r in con.sql(f"describe feat_{W}m").fetchall()]
    drop = [c for c in WALLET_COLS if c in cols]  # re-runnable: replace old wallet columns
    base = f"f.* exclude ({', '.join(drop)})" if drop else "f.*"
    con.sql(f"""
    create or replace table feat_{W}m as
    with eb as (   -- early buyers known at decision time
      select distinct f.mint, f.dts, t.wallet
      from feat_{W}m f join trades t on t.mint=f.mint and t.side='buy' and t.ts <= f.dts
    ),
    scored as (
      select eb.mint, eb.wallet, h.n_prior, h.hits2x, h.sum_log_mult
      from eb asof left join wallet_hist h on eb.wallet = h.wallet and h.resolved_ts <= eb.dts
    ),
    agg as (
      select mint,
        count(*) filter (where n_prior >= 5)                                  buyers_with_history,
        count(*) filter (where n_prior >= 10 and hits2x / n_prior >= 0.3)     smart_buyers,
        count(*) filter (where n_prior >= 10 and sum_log_mult / n_prior > 0)  positive_ev_buyers,
        avg(hits2x / n_prior) filter (where n_prior >= 5)                     avg_buyer_hit_rate,
        avg(sum_log_mult / n_prior) filter (where n_prior >= 5)               avg_buyer_log_mult
      from scored group by 1
    )
    select {base}, agg.* exclude (mint) from feat_{W}m f left join agg using (mint)""")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="research.duckdb")
    ap.add_argument("--minutes", type=int, nargs="+", default=[2, 5, 15, 30])
    ap.add_argument("--delay", type=int, default=3)
    a = ap.parse_args()
    con = duckdb.connect(a.db)
    build_history(con, a.delay)
    print("wallet first-buys scored:", con.sql("select count(*) from wallet_buys").fetchall()[0][0])
    for W in a.minutes:
        add_features(con, W)
        print(W, "min: wallet features added")


if __name__ == "__main__":
    main()
