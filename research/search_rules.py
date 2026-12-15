"""Brute-force rule search on TRAIN windows (w1-w4), 5-minute entry.

Every single feature and every pair of features is cut into quintiles; every cell is evaluated with several exits.
Costs are conservative (0.96 round trip: 1.25% fee per side plus slippage and network). A rule qualifies only if its
mean net return is positive in all four TRAIN windows with at least 100 trades in each. Test windows are not touched.
"""
import itertools, numpy as np, pandas as pd

COST = 0.96
d = pd.read_parquet("/home/claude/data/train_5m.parquet")
feats = ["n_trades", "uniq_buyers", "sol_in", "sol_out", "net_sol", "sell_ratio", "sol_per_buyer", "bundle_share",
         "dev_share", "dev_sold_frac", "median_buy_sol", "dust_buy_share", "last_min_share", "curve_progress",
         "price_mult_since_first", "top10_share", "top1_share", "holders", "hour_utc", "creator_prior_launches",
         "creator_prior_grads", "entry_liq_sol"]

m1, m6, mx = d.mult_1h.clip(upper=100), d.mult_6h.clip(upper=100), d.max_mult_1h
exits = {"hold1h": m1 * COST - 1, "hold6h": m6 * COST - 1}
for tp in (1.25, 1.5, 2.0, 3.0):
    exits[f"tp{tp}_1h"] = np.where(mx >= tp, tp, m1) * COST - 1
E = pd.DataFrame(exits)
ex_names = list(E.columns)

EDGES = {}
for f in feats:
    x = d[f].astype(float).replace([np.inf, -np.inf], np.nan).fillna(-1)
    EDGES[f] = np.unique(np.quantile(x, [0.2, 0.4, 0.6, 0.8]))
    d[f"_q_{f}"] = np.searchsorted(EDGES[f], x, side="right").astype(np.int8)
pd.Series({k: v.tolist() for k, v in EDGES.items()}).to_json("/home/claude/data/rule_edges.json")

def evaluate(keys):
    g = pd.concat([d[[f"_q_{k}" for k in keys] + ["w"]], E], axis=1).groupby([f"_q_{k}" for k in keys] + ["w"])
    mean, n = g.mean(), g.size()
    rows = []
    for cell in mean.index.droplevel(-1).unique():
        sub, cnt = mean.loc[cell], n.loc[cell]
        if len(sub) < 4 or cnt.min() < 100:
            continue
        for e in ex_names:
            rows.append(dict(rule=" & ".join(f"{k} q{c + 1}" for k, c in zip(keys, cell if isinstance(cell, tuple) else (cell,))),
                             exit=e, worst=sub[e].min(), mean=sub[e].mean(), n=int(cnt.sum()), per_window=sub[e].round(3).tolist()))
    return rows

rows = []
for k in feats:
    rows += evaluate([k])
for a, b in itertools.combinations(feats, 2):
    rows += evaluate([a, b])
o = pd.DataFrame(rows).sort_values("worst", ascending=False)
o.to_parquet("/home/claude/data/rule_search.parquet")
print("rules tested:", len(o), "| positive in all 4 windows:", int((o.worst > 0).sum()))
pd.set_option("display.width", 250)
print(o.head(25).to_string(index=False))
