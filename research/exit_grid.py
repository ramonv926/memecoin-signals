"""Exit-rule grid on real trade paths (TRAIN windows), for a candidate set at a snapshot.

For every candidate token, replays each trade after entry (6h horizon). Rule = take-profit multiple, stop-loss
multiple, max hold. Triggers fire on the trade that crosses the level; the fill is the price 3 seconds later
(last trade at or before trigger + 3s), so fast dumps fill worse than the stop level. Unfilled -> sold at the
price when max hold expires. Costs: 1.25% fee + ~0.33% slippage per side, ~1% for network fees on a 0.1 SOL
position => net factor 0.96.

Usage: python research/exit_grid.py 5 "uniq_buyers >= 30 and trades_last_min > 0"
"""
import sys, itertools
import duckdb, numpy as np, pandas as pd

W = int(sys.argv[1]); WHERE = sys.argv[2]
if WHERE.startswith("@"): WHERE = open(WHERE[1:]).read()  # read a long filter from a file
WINS = sys.argv[3].split(",") if len(sys.argv) > 3 else ["w1", "w2", "w3", "w4"]
DB = "/home/claude/data/db"; NET = 0.96; DELAY = 3
out = []
for w in WINS:
    c = duckdb.connect(f"{DB}/{w}.duckdb", read_only=True)
    c.sql("set temp_directory='/home/claude/data/tmp'; set memory_limit='5GB'; set threads=2")
    c.sql(f"""create temp table cand as select row_number() over () id, f.mint, o.entry_ts, o.entry_price
              from feat_{W}m f join out_{W}m o using (mint) where f.n_trades > 0 and not f.mayhem and ({WHERE})""")
    p = c.sql(f"""
      with p as (select c.id, epoch(t.ts) - epoch(c.entry_ts) s, t.price_sol / c.entry_price m, t.ts
                 from cand c join (select mint, ts, price_sol from trades) t using (mint)
                 where t.ts > c.entry_ts and t.ts <= c.entry_ts + interval 6 hour)
      select id, s::float s, m::float m,
             last_value(m) over (partition by id order by ts range between current row and interval {DELAY} second following)::float md
      from p order by id, s""").fetchnumpy()
    n = c.sql("select count(*) from cand").fetchall()[0][0]
    ids, s, m, md = p["id"], p["s"], p["m"], p["md"]
    starts = np.flatnonzero(np.r_[True, ids[1:] != ids[:-1]]); gid = ids[starts]
    BIG = len(ids) + 1; idx = np.arange(len(ids))
    def first(mask):  # first index per token where mask is true, else BIG
        return np.minimum.reduceat(np.where(mask, idx, BIG), starts)
    for tp, sl, H in itertools.product([1.3, 1.5, 2, 3, 5, 99], [0.5, 0.7, 0.85, 0.0], [900, 3600, 21600]):
        inh = s <= H
        i_tp = first((m >= tp) & inh); i_sl = first((m <= sl) & inh)
        lastin = np.maximum.reduceat(np.where(inh, idx, -1), starts)      # last trade inside the horizon
        hit = np.minimum(i_tp, i_sl)
        ex = np.where(hit < BIG, md[np.minimum(hit, len(ids) - 1)], np.where(lastin >= 0, m[np.maximum(lastin, 0)], 1.0))
        r = np.full(n, NET - 1.0)                                         # tokens with no trade after entry: flat, lose costs
        r[gid - 1] = np.minimum(ex, 100) * NET - 1
        out.append(dict(w=w, tp=tp, sl=sl, H=H, n=n, mean=r.mean(), win=(r > 0).mean(), tp_hit=(i_tp < i_sl).sum() / n))
    print(w, "candidates", n, "path rows", len(ids), flush=True)
o = pd.DataFrame(out)
g = o.groupby(["tp", "sl", "H"]).apply(lambda x: pd.Series(dict(mean=np.average(x["mean"], weights=x.n), worst_w=x["mean"].min(),
      best_w=x["mean"].max(), win=np.average(x.win, weights=x.n), tp_hit=np.average(x.tp_hit, weights=x.n), n=x.n.sum()))).reset_index()
pd.set_option("display.width", 200); pd.set_option("display.float_format", lambda v: f"{v:.3f}")
print(g.sort_values("mean", ascending=False).head(10).to_string(index=False)); print("worst:"); print(g.sort_values("mean").head(3).to_string(index=False))
