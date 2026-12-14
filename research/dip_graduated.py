"""Buy graduated tokens after a deep fall from their post-graduation peak (TRAIN windows).

Event: first PumpSwap trade at which price <= (1 - D) x running peak since graduation, with pool SOL liquidity >= LIQ.
Entry 3s later at spot. Returns at 1h / 6h / 24h and best exit seen (max within 24h), net factor 0.96, cap 100x.
Only events with >= 24h of data left in the window are used. One event per token and depth.
"""
import sys, duckdb, pandas as pd
DB = "/home/claude/data/db"; NET = 0.96; rows = []
ENDS = {"w1": "2025-07-22", "w2": "2025-10-16", "w3": "2026-01-16", "w4": "2026-02-16"}
for w in sys.argv[1:]:
    c = duckdb.connect(f"{DB}/{w}.duckdb", read_only=True)
    c.sql("set temp_directory='/home/claude/data/tmp'; set memory_limit='5GB'; set threads=2")
    c.sql("""create temp table a as
      select mint, ts, price_sol, liq_sol, max(price_sol) over (partition by mint order by ts rows between unbounded preceding and current row) peak,
             min(ts) over (partition by mint) t0
      from trades where venue = 'amm'""")
    for D in (0.5, 0.7, 0.85, 0.95):
        c.sql(f"""create or replace temp table ev as
          select mint, min(ts) ev_ts, arg_min(liq_sol, ts) liq, arg_min(epoch(ts) - epoch(t0), ts) age_s
          from a where price_sol <= (1 - {D}) * peak and liq_sol >= 5 group by 1
          having min(ts) < timestamp '{ENDS[w]}' - interval 24 hour""")
        c.sql("create or replace temp table tp as select mint, ts, price_sol from trades where venue = 'amm'")
        c.sql("create or replace temp table e as select ev.*, tp.price_sol p0 from ev asof join tp on ev.mint = tp.mint and ev.ev_ts + interval 3 second >= tp.ts")
        q = "select e.mint, e.liq, e.age_s"
        d = c.sql(f"""with x as (select e.mint, e.liq, e.age_s, e.p0, e.ev_ts, t.ts, t.price_sol / e.p0 m
                       from e join tp t on t.mint = e.mint and t.ts > e.ev_ts + interval 3 second and t.ts <= e.ev_ts + interval 24 hour)
                     select e.mint, any_value(e.liq) liq, any_value(e.age_s) age_s,
                       coalesce(arg_max(m, x.ts) filter (where x.ts <= x.ev_ts + interval 1 hour), 1) m1h,
                       coalesce(arg_max(m, x.ts) filter (where x.ts <= x.ev_ts + interval 6 hour), 1) m6h,
                       coalesce(arg_max(m, x.ts), 1) m24h, coalesce(max(m), 1) mmax, coalesce(min(m), 1) mmin
                     from e left join x using (mint) group by 1""").df()
        d["w"] = w; d["D"] = D; rows.append(d)
d = pd.concat(rows)
for k in ("m1h", "m6h", "m24h"): d["r" + k[1:]] = d[k].clip(upper=100) * NET - 1
pd.set_option("display.width", 200); pd.set_option("display.float_format", lambda v: f"{v:.3f}")
g = d.groupby(["D", "w"]).agg(n=("r1h", "size"), r1h=("r1h", "mean"), r6h=("r6h", "mean"), r24h=("r24h", "mean"),
      med24=("r24h", "median"), hit2x=("mmax", lambda s: (s >= 2).mean()), halved=("mmin", lambda s: (s <= 0.5).mean()))
print(g.to_string())
d.to_parquet("/home/claude/data/dip_events.parquet")
