"""First-pass ranking of snapshot features on TRAIN windows only (w1-w4). Never run on test windows.

Label: net return if bought at the snapshot (+delay) and sold 1h later at spot, after 1.25% fee each side,
multiples capped at 100x so single freak tokens cannot drive a mean. Also 6h return and 2x-in-1h hit rate.
For each feature: split tokens into deciles (per window), report the best decile and whether it is the
best in every window (consistency), versus the all-token baseline.
"""
import sys
import duckdb, numpy as np, pandas as pd

DB = "/home/claude/data/db"; W = int(sys.argv[1]) if len(sys.argv) > 1 else 5
TRAIN = ["w1", "w2", "w3", "w4"]
frames = []
for w in TRAIN:
    c = duckdb.connect(f"{DB}/{w}.duckdb", read_only=True)
    df = c.sql(f"""select f.* exclude (creator, created_ts, dts), o.mult_1h, o.mult_6h, o.max_mult_1h, o.min_mult_1h,
                   o.trades_after, o.graduated_after, o.entry_liq_sol
                   from feat_{W}m f join out_{W}m o using (mint) where f.n_trades > 0 and not f.mayhem""").df()
    df["w"] = w; frames.append(df)
d = pd.concat(frames, ignore_index=True)
FEE = 0.9875 ** 2
d["r1h"] = d.mult_1h.clip(upper=100) * FEE - 1
d["r6h"] = d.mult_6h.clip(upper=100) * FEE - 1
d["hit2x"] = (d.max_mult_1h >= 2).astype(float)
d["net_sol"] = d.sol_in - d.sol_out
d["sell_ratio"] = d.n_sells / d.n_trades
d["sol_per_buyer"] = d.sol_in / d.uniq_buyers.clip(lower=1)
d["bundle_share"] = d.bundle_sol / d.sol_in.clip(lower=1e-9)
d["dev_share"] = d.dev_buy_sol / d.sol_in.clip(lower=1e-9)
d["dev_sold_frac"] = d.dev_sold_frac.fillna(0).clip(upper=1)
d["last_min_share"] = d.trades_last_min / d.n_trades
feats = ["n_trades", "uniq_buyers", "uniq_sellers", "sol_in", "net_sol", "sell_ratio", "sol_per_buyer", "bundle_sol",
         "bundle_share", "bundle_wallets", "dev_buy_sol", "dev_share", "dev_sold_frac", "median_buy_sol", "dust_buy_share",
         "trades_last_min", "last_min_share", "curve_progress", "price_mult_since_first", "top10_share", "top1_share",
         "holders", "hour_utc", "creator_prior_launches", "creator_prior_grads"]
base = d.groupby("w")[["r1h", "r6h", "hit2x"]].mean()
print(f"snapshot {W}m | tokens {len(d):,} | baseline r1h {d.r1h.mean():+.3f} r6h {d.r6h.mean():+.3f} hit2x {d.hit2x.mean():.4f}")
rows = []
for f in feats:
    x = d[f].astype(float)
    d["_b"] = d.groupby("w")[f].transform(lambda s: pd.qcut(s.rank(method="first"), 10, labels=False))
    g = d.groupby("_b").agg(r1h=("r1h", "mean"), r6h=("r6h", "mean"), hit=("hit2x", "mean"), n=("r1h", "size"), lo=(f, "min"), hi=(f, "max"))
    for side, b in (("top", 9), ("bottom", 0)):
        pw = d[d._b == b].groupby("w").r1h.mean()
        rows.append(dict(feature=f, decile=side, range=f"{g.lo[b]:.3g}..{g.hi[b]:.3g}", r1h=g.r1h[b], r6h=g.r6h[b], hit2x=g.hit[b],
                         windows_beating_base=int((pw > base.r1h).sum()), worst_window_r1h=pw.min(),
                         corr=np.corrcoef(g.index, g.r1h)[0, 1]))
out = pd.DataFrame(rows).sort_values("r1h", ascending=False)
pd.set_option("display.width", 250); pd.set_option("display.float_format", lambda v: f"{v:.3f}")
print(out.head(14).to_string(index=False)); print("..."); print(out.tail(8).to_string(index=False))
d.drop(columns=["_b"]).to_parquet(f"/home/claude/data/train_{W}m.parquet")
