"""Does a wallet's past record predict its next pick? Walk-forward, follower's point of view.

wallet_buys (stored per window): each wallet's first buy of a token within 30 min of launch (creator excluded).
  r1h = what a copier gets entering 3s after that buy at spot and selling 1h later, net of costs (factor 0.96), cap 100x.
  The outcome becomes known at resolved_ts = buy_ts + 1h.
For every buy we attach the wallet's record using only outcomes resolved before that buy (ASOF join):
  n_prior, prior mean r1h, prior share of positive outcomes. Then we ask: do buys by wallets with good priors do better?

Usage: python research/wallet_follow.py w1 [w2 ...]
"""
import sys
import duckdb, pandas as pd

DB = "/home/claude/data/db"; NET = 0.96
for w in sys.argv[1:]:
    c = duckdb.connect(f"{DB}/{w}.duckdb")
    c.sql("set temp_directory='/home/claude/data/tmp'; set memory_limit='5GB'; set threads=2; set preserve_insertion_order=false")
    c.sql("create or replace temp table tp as select mint, ts, price_sol from trades")
    c.sql("""create or replace temp table fb as
      select t.wallet, t.mint, min(t.ts) buy_ts, epoch(min(t.ts)) - epoch(any_value(l.created_ts)) age_s, arg_min(t.sol, t.ts) buy_sol
      from trades t join launches l using (mint)
      where t.venue = 'pump' and t.side = 'buy' and t.ts <= l.created_ts + interval 30 minute and t.wallet <> l.creator
        and not t.mayhem
      group by 1, 2""")
    c.sql("""create or replace temp table fb1 as
      select fb.*, tp.price_sol entry_price from fb asof join tp on fb.mint = tp.mint and fb.buy_ts + interval 3 second >= tp.ts""")
    c.sql(f"""create or replace temp table fb2 as
      select fb1.*, buy_ts + interval 1 hour resolved_ts,
             least(tp.price_sol / entry_price, 100) * {NET} - 1 r1h
      from fb1 asof join tp on fb1.mint = tp.mint and fb1.buy_ts + interval 1 hour >= tp.ts""")
    c.sql("""create or replace temp table cum as
      select wallet, resolved_ts, count(*) over x n_prior, sum(r1h) over x sum_r, sum((r1h > 0)::int) over x n_pos
      from fb2 window x as (partition by wallet order by resolved_ts rows between unbounded preceding and current row)""")
    c.sql("""create or replace table wallet_buys as
      select b.wallet, b.mint, b.buy_ts, b.age_s, b.buy_sol, b.r1h,
             coalesce(cum.n_prior, 0) n_prior, cum.sum_r / cum.n_prior prior_mean_r, cum.n_pos / cum.n_prior prior_pos_rate
      from fb2 b asof left join cum on b.wallet = cum.wallet and b.buy_ts >= cum.resolved_ts""")
    print(w, c.sql("""select count(*) buys, count(distinct wallet) wallets, round(avg(r1h), 4) mean_r1h,
                      count(*) filter (where n_prior >= 20) buys_by_wallets_with_20_prior from wallet_buys""").fetchall(), flush=True)
