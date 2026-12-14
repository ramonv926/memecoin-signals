"""Copy a proven wallet's buy AND its exit (TRAIN windows). Walk-forward: wallet qualifies at buy time on resolved priors.

Leader set: n_prior >= 50 and prior mean copier r1h > +10% (also reports top prior decile-ish: prior_mean_r > 0).
Copier: buys 3s after the leader's first buy at spot; sells 3s after the leader's first sell of that token at spot;
if the leader has not sold within 6h, sells at 6h. Net cost factor 0.96, multiples capped at 100x.
"""
import sys, duckdb, pandas as pd
DB = "/home/claude/data/db"; NET = 0.96; rows = []
for w in sys.argv[1:]:
    c = duckdb.connect(f"{DB}/{w}.duckdb", read_only=True)
    c.sql("set temp_directory='/home/claude/data/tmp'; set memory_limit='5GB'; set threads=2")
    c.sql("create temp table lb as select wallet, mint, buy_ts, prior_mean_r, n_prior, r1h from wallet_buys where n_prior >= 50 and prior_mean_r > 0")
    c.sql("""create temp table ls as
      select lb.wallet, lb.mint, any_value(lb.buy_ts) buy_ts, any_value(lb.prior_mean_r) prior_mean_r, any_value(lb.r1h) r1h,
             min(t.ts) sell_ts
      from lb left join (select wallet, mint, ts from trades where side = 'sell') t
        on t.wallet = lb.wallet and t.mint = lb.mint and t.ts > lb.buy_ts and t.ts <= lb.buy_ts + interval 6 hour
      group by 1, 2""")
    c.sql("create temp table tp as select mint, ts, price_sol from trades")
    c.sql("""create temp table a as select ls.*, coalesce(sell_ts, buy_ts + interval 6 hour) + interval 3 second exit_ts,
             tp.price_sol entry_price from ls asof join tp on ls.mint = tp.mint and ls.buy_ts + interval 3 second >= tp.ts""")
    c.sql("""create temp table own as select a.wallet, a.mint, tp.price_sol own_price
             from a asof join tp on a.mint = tp.mint and a.buy_ts >= tp.ts""")
    d = c.sql(f"""select a.prior_mean_r, a.r1h, (a.sell_ts is not null) sold, epoch(a.exit_ts) - epoch(a.buy_ts) hold_s,
                 least(tp.price_sol / a.entry_price, 100) * {NET} - 1 r_mirror
                 from a asof join tp on a.mint = tp.mint and a.exit_ts >= tp.ts""").df()
    d["w"] = w; rows.append(d)
d = pd.concat(rows)
pd.set_option("display.width", 200); pd.set_option("display.float_format", lambda v: f"{v:.3f}")
for name, s in (("prior mean > 0", d), ("prior mean > +10%", d[d.prior_mean_r > 0.10]), ("prior mean > +30%", d[d.prior_mean_r > 0.30])):
    print(f"\n{name}: buys {len(s):,} | mirror-exit mean {s.r_mirror.mean():+.3f} median {s.r_mirror.median():+.3f} win {(s.r_mirror > 0).mean():.3f}"
          f" | hold-1h mean {s.r1h.mean():+.3f} | leader sold within 6h {s.sold.mean():.2f} | median hold {s.hold_s.median():.0f}s")
    print(s.groupby("w").agg(buys=("r_mirror", "size"), mirror=("r_mirror", "mean"), win=("r_mirror", lambda x: (x > 0).mean())).T.to_string())
    f = s[s.hold_s > 30]
    print(f"  leader held > 30s: buys {len(f):,} mirror mean {f.r_mirror.mean():+.3f} | by window", f.groupby('w').r_mirror.mean().round(3).tolist())
