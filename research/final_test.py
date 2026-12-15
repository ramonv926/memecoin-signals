"""Single final check on the untouched TEST windows (w5 Jun, w6 Aug, w7 Nov-Dec 2026).

Pre-registered before running (Dec 15, 2026):
  Candidate: combined gradient-boosted model, trained on ALL TRAIN windows (w1-w4), 5-min snapshot, 1h hold.
  Picks: top 0.1% and top 1% of model scores within each test window.
  Pass: mean net 1h return after 0.96 round-trip cost > 0 in EVERY test window AND pooled mean > +10%
        (the GATES.md bar), with at least 100 trades pooled. Anything else = fail. Run once, no retuning.
"""
import duckdb, numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

COST, DB = 0.96, "/home/claude/data/db"
feats = ["n_trades", "n_buys", "n_sells", "uniq_buyers", "uniq_sellers", "sol_in", "sol_out", "net_sol", "sell_ratio",
         "sol_per_buyer", "bundle_sol", "bundle_share", "bundle_wallets", "dev_buy_sol", "dev_share", "dev_sold_frac",
         "median_buy_sol", "dust_buy_share", "trades_last_min", "last_min_share", "curve_progress", "price_mult_since_first",
         "top10_share", "top1_share", "holders", "hour_utc", "creator_prior_launches", "creator_prior_grads"]

def derive(d):
    d["net_sol"] = d.sol_in - d.sol_out
    d["sell_ratio"] = d.n_sells / d.n_trades
    d["sol_per_buyer"] = d.sol_in / d.uniq_buyers.clip(lower=1)
    d["bundle_share"] = d.bundle_sol / d.sol_in.clip(lower=1e-9)
    d["dev_share"] = d.dev_buy_sol / d.sol_in.clip(lower=1e-9)
    d["dev_sold_frac"] = d.dev_sold_frac.fillna(0).clip(upper=1)
    d["last_min_share"] = d.trades_last_min / d.n_trades
    return d

tr = pd.read_parquet("/home/claude/data/train_5m.parquet")
m = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.06, max_leaf_nodes=63, min_samples_leaf=200, random_state=0)
m.fit(tr[feats], tr.mult_1h.clip(upper=5) * 0.9752 - 1)

rows, picks = [], []
for w in ["w5", "w6", "w7"]:
    c = duckdb.connect(f"{DB}/{w}.duckdb", read_only=True)
    d = c.sql("""select f.* exclude (creator, created_ts, dts), o.mult_1h, o.max_mult_1h, o.trades_after
                 from feat_5m f join out_5m o using (mint) where f.n_trades > 0 and not f.mayhem""").df()
    d = derive(d); d["p"] = m.predict(d[feats]); d["r"] = d.mult_1h.clip(upper=100) * COST - 1
    d = d.sort_values("p", ascending=False)
    for name, q in (("top 0.1%", 0.001), ("top 1%", 0.01), ("all", 1.0)):
        s = d.head(max(1, int(len(d) * q)))
        rows.append(dict(window=w, picks=name, n=len(s), mean=s.r.mean(), median=s.r.median(), win=(s.r > 0).mean(),
                         hit2x=(s.max_mult_1h >= 2).mean()))
        if name == "top 0.1%":
            picks.append(s.assign(window=w)[["window", "r"]])
o = pd.DataFrame(rows); pd.set_option("display.width", 200)
print(o.to_string(index=False, float_format=lambda v: f"{v:.3f}"))
p = pd.concat(picks)
boot = [p.r.sample(len(p), replace=True).mean() for _ in range(2000)]
top = o[o.picks == "top 0.1%"]
ok = (top["mean"] > 0).all() and p.r.mean() > 0.10 and len(p) >= 100
print(f"\npooled top 0.1%: n={len(p)} mean={p.r.mean():+.3f} 95% CI [{np.percentile(boot, 2.5):+.3f}, {np.percentile(boot, 97.5):+.3f}]")
print("RESULT:", "PASS" if ok else "FAIL")
o.to_csv("results/final_test.csv", index=False)
