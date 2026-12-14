"""Last check: all snapshot features combined in one model (TRAIN windows, leave-one-window-out).

Gradient-boosted trees predict the net 1h return from the 5-minute snapshot features. For each held-out window the
model is trained on the other three, then we look at the tokens it ranks highest in the unseen window.
"""
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

d = pd.read_parquet("/home/claude/data/train_5m.parquet")
feats = ["n_trades", "n_buys", "n_sells", "uniq_buyers", "uniq_sellers", "sol_in", "sol_out", "net_sol", "sell_ratio",
         "sol_per_buyer", "bundle_sol", "bundle_share", "bundle_wallets", "dev_buy_sol", "dev_share", "dev_sold_frac",
         "median_buy_sol", "dust_buy_share", "trades_last_min", "last_min_share", "curve_progress", "price_mult_since_first",
         "top10_share", "top1_share", "holders", "hour_utc", "creator_prior_launches", "creator_prior_grads"]
d["y"] = d.mult_1h.clip(upper=5) * 0.9752 - 1          # clipped target so freak winners do not dominate the fit
rows = []
for w in ["w1", "w2", "w3", "w4"]:
    tr, te = d[d.w != w], d[d.w == w].copy()
    m = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.06, max_leaf_nodes=63, min_samples_leaf=200, random_state=0)
    m.fit(tr[feats], tr.y)
    te["p"] = m.predict(te[feats]); te = te.sort_values("p", ascending=False)
    for name, k in (("top 0.1%", int(len(te) * 0.001)), ("top 1%", int(len(te) * 0.01)), ("top 10%", int(len(te) * 0.1)), ("all", len(te))):
        s = te.head(k)
        rows.append(dict(held_out=w, picks=name, n=k, predicted=s.p.mean(), r1h=s.r1h.mean(), r1h_median=s.r1h.median(),
                         r6h=s.r6h.mean(), win=(s.r1h > 0).mean(), hit2x=s.hit2x.mean(), still_trading=(s.trades_after > 0).mean()))
o = pd.DataFrame(rows); pd.set_option("display.width", 220); pd.set_option("display.float_format", lambda v: f"{v:.3f}")
print(o.to_string(index=False)); o.to_csv("results/combined_model.csv", index=False)
