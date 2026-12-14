"""Per-token decision snapshots (features) and what happened afterwards (outcomes).

Strict no-lookahead rule: features for a token at decision time D use only data with ts <= D.
Outcomes start from the first trade after D + execution delay.

Usage:
  python research/features.py --db research.duckdb --minutes 2 5 15 30 --delay 3
"""
import argparse

import duckdb

CURVE_TOKENS = 793_100_000  # tradable tokens on the pump.fun bonding curve


def build(con, W: int, delay_s: int):
    con.sql(f"""
    create or replace temp table d as
      select l.mint, l.creator, l.created_ts, l.created_ts + interval {W} minute as dts
      from launches l""")

    # ---- features: only trades up to the decision time
    con.sql(f"""
    create or replace table feat_{W}m as
    with t as (
      select t.*, d.creator, d.created_ts, d.dts
      from trades t join d using (mint)
      where t.ts <= d.dts
    ),
    first_slot as (select mint, min(slot) s0 from t group by 1),
    holders as (
      select mint, wallet, sum(case when side='buy' then tokens else -tokens end) net
      from t group by 1,2
    ),
    hold_rank as (
      select mint, net, row_number() over (partition by mint order by net desc) rk,
             sum(greatest(net,0)) over (partition by mint) tot
      from holders
    ),
    top as (
      select mint, sum(case when rk<=10 then greatest(net,0) end)/nullif(any_value(tot),0) top10_share,
             max(case when rk=1 then greatest(net,0) end)/nullif(any_value(tot),0) top1_share,
             count(*) filter (where net>0) holders
      from hold_rank group by 1
    )
    select d.mint, d.creator, d.created_ts, d.dts,
      count(t.ts)                                                   n_trades,
      count(t.ts) filter (where side='buy')                         n_buys,
      count(t.ts) filter (where side='sell')                        n_sells,
      count(distinct t.wallet) filter (where side='buy')            uniq_buyers,
      count(distinct t.wallet) filter (where side='sell')           uniq_sellers,
      coalesce(sum(sol) filter (where side='buy'),0)                sol_in,
      coalesce(sum(sol) filter (where side='sell'),0)               sol_out,
      coalesce(sum(sol) filter (where side='buy' and t.slot=fs.s0),0)       bundle_sol,
      count(distinct t.wallet) filter (where side='buy' and t.slot=fs.s0)   bundle_wallets,
      coalesce(sum(sol) filter (where side='buy' and t.wallet=d.creator),0) dev_buy_sol,
      coalesce(sum(tokens) filter (where side='sell' and t.wallet=d.creator),0)
        / nullif(sum(tokens) filter (where side='buy' and t.wallet=d.creator),0) dev_sold_frac,
      median(sol) filter (where side='buy')                         median_buy_sol,
      avg(case when side='buy' and sol < 0.05 then 1.0 when side='buy' then 0.0 end) dust_buy_share,
      count(t.ts) filter (where t.ts > d.dts - interval 1 minute)   trades_last_min,
      sum(case when side='buy' then tokens else -tokens end) / {CURVE_TOKENS} curve_progress,
      arg_max(price_sol, t.ts) / nullif(arg_min(price_sol, t.ts),0) price_mult_since_first,
      arg_max(price_sol, t.ts)                                      last_price_sol,
      any_value(top.top10_share) top10_share, any_value(top.top1_share) top1_share,
      any_value(top.holders) holders,
      hour(d.created_ts) hour_utc,
      coalesce(bool_or(t.mayhem), false) mayhem
    from d
    left join t using (mint)
    left join first_slot fs using (mint)
    left join top using (mint)
    group by all""")

    # creator history known at decision time (no lookahead). Uses launches_all (full history) when present.
    la = "launches_all" if "launches_all" in [r[0] for r in con.sql("show tables").fetchall()] else "launches"
    con.sql(f"""
    create or replace table feat_{W}m as
    with rk as (select mint, row_number() over (partition by creator order by created_ts) - 1 n from {la}),
    cg as (select l.creator, l.created_ts, m.migrated_ts from {la} l join migrations m using (mint)),
    g as (select f.mint, count(*) n from feat_{W}m f join cg on cg.creator = f.creator
          where cg.created_ts < f.created_ts and cg.migrated_ts <= f.dts group by 1)
    select f.*, coalesce(rk.n, 0) creator_prior_launches, coalesce(g.n, 0) creator_prior_grads
    from feat_{W}m f left join rk using (mint) left join g using (mint)""")

    # ---- outcomes: entry at first trade after dts + delay, then track price
    con.sql(f"""
    create or replace table out_{W}m as
    with e as (
      select d.mint, d.dts, min_by(t.price_sol, t.ts) entry_price, min(t.ts) entry_ts
      from d join trades t using (mint)
      where t.ts >= d.dts + interval {delay_s} second
      group by 1,2
    ),
    p as (
      select e.mint, e.entry_price, e.entry_ts, t.ts, t.price_sol / e.entry_price mult
      from e join trades t using (mint) where t.ts >= e.entry_ts and t.ts <= e.entry_ts + interval 24 hour
    )
    select mint, any_value(entry_price) entry_price, any_value(entry_ts) entry_ts,
      max(mult) filter (where ts <= entry_ts + interval 1 hour)  max_mult_1h,
      max(mult) filter (where ts <= entry_ts + interval 6 hour)  max_mult_6h,
      max(mult)                                                  max_mult_24h,
      min(mult) filter (where ts <= entry_ts + interval 1 hour)  min_mult_1h,
      arg_max(mult, ts)                                          last_mult_24h,
      (select count(*)>0 from migrations m where m.mint=p.mint and m.migrated_ts > any_value(p.entry_ts)) graduated_after
    from p group by mint""")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="research.duckdb")
    ap.add_argument("--minutes", type=int, nargs="+", default=[2, 5, 15, 30])
    ap.add_argument("--delay", type=int, default=3, help="seconds between signal and fill")
    a = ap.parse_args()
    con = duckdb.connect(a.db)
    for W in a.minutes:
        build(con, W, a.delay)
        print(W, "min:", con.sql(f"select count(*) from feat_{W}m").fetchall()[0][0], "tokens,",
              con.sql(f"select count(*) from out_{W}m").fetchall()[0][0], "with outcomes")


if __name__ == "__main__":
    main()
