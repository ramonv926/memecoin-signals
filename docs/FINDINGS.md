# Findings log (TRAIN windows only unless stated)

## 2026-12-14: data quality
- Side pools on PumpSwap (permissionless, e.g. 0.003 SOL of liquidity) produce absurd prices. Only AMM trades after the
  token's own graduation in a pool with >= 1 SOL liquidity are kept. Multiples are capped at 100x in rankings.
- Entry is always at spot at snapshot + delay (never the next trade's price).
- Mayhem-mode and USDC-quoted tokens are 2026 structures absent from TRAIN; analyse separately.

## 2026-12-14: first single-factor ranking, 5-minute snapshot, hold 1h, fees on (research/rank_features.py)
- 1,138,346 regular tokens in w1-w4. Baseline: -3.9% at 1h, 1.35% hit 2x within 1h.
- No single-feature decile has a positive 1h hold return. The "best" deciles are dead tokens that only lose fees (~-2.5%).
- The most active tokens at minute 5 (many buyers, strong inflow, price already up, well-distributed holders) have the
  highest 2x hit rates (10-15%) AND the worst average returns (-14% to -21%), in all four windows.
- Inside the active subset (>= 30 buyers, still trading; 94,151 tokens): top quintile by net inflow (> 16 SOL) or by
  price run-up (> 1.8x) loses ~33% on average over the next hour while 26% of them touch 2x. Stable across w1-w4
  (-30% to -37%). Momentum-chasing at minute 5 with a simple hold is a consistent loser.
- Open questions: other snapshot times (30s-2m; 15m-6h survivors), exit rules on the 26% that touch 2x, wallet track
  records, combinations of features, entries around graduation.

## 2026-12-14: entry times, exit rules, wallet copying (TRAIN w1-w4, regular tokens)
- Entry time: buy-and-hold is negative at every snapshot tested (1, 5, 15, 60, 360 min). Among tokens still trading
  at the snapshot, mean 1h return: -6.0% (1m), -9.9% (15m), -5.9% (60m), -4.5% (360m). No feature quintile is
  positive; the most active/most distributed tokens are always the worst (-13% to -26%).
- Exit rules (research/exit_grid.py, real trade paths, fills 3s after trigger): 94,151 active tokens at 5m, 72
  TP/SL/time combinations. Best = TP 1.3x / SL 0.85 / 15 min: -7.2% per trade (range -7.0%..-7.5% by window).
  Pure hold 6h: -22.5%. Exits reduce the loss, none makes it positive.
- Wallet copying (research/wallet_follow.py): 24.9M early first-buys. A copier entering 3s later and selling at 1h
  averages -25% to -29%. Wallet track records ARE persistent (walk-forward, >= 20 resolved prior buys, 14.1M buys):
  worst prior decile -44.7%, best prior decile -13.8%, monotonic in between. But even wallets with prior mean > +10%
  and >= 50 priors (8,187 wallets, 389,719 buys) give the copier -12.2% (median -35% to -53%), negative in all 4 windows.
- Reading: after launch, the average buyer on the bonding curve is exit liquidity at every horizon we can reach with a
  3-second delay. Selection on public on-chain features changes how much is lost, not the sign.
- Still untested: mirroring the leader's exits, entries after graduation / deep drawdown, social signals,
  mayhem-mode tokens (Aug 2026 anomaly), and using these results as an avoid-filter.

## 2026-12-14: four remaining tests (TRAIN)
- Mirror exits (research/mirror_exit.py): copy proven wallets' buy and sell, 3s behind each. 816,988 buys (prior mean > 0,
  >= 50 priors): -5.2% mean, negative in all 4 windows (-4.6%..-5.5%); stricter wallet cuts do not help (-5.0%).
  These wallets hold a median of ~45 seconds: they are scalping bots; a 3s-late copier pays more in costs than they make.
- Dip-buying graduated tokens (research/dip_graduated.py): first fall of 50/70/85/95% from post-graduation peak,
  pool >= 5 SOL. Negative at 1h, 6h and 24h in every window and depth except one cell (w2, -50%, 1h: +4%).
  24h mean -5%..-43%; after a -50% fall, 83-88% of tokens halve again.
- Mayhem mode: only the baseline was looked at (test-era structure). Aug 2026 positive, Jun and Nov 2026 not. Unstable.
- X mentions before the 5-minute snapshot (research/social_sample.py; 6,000 random active tokens from w3+w4, ~$0.83):
  7.7% have at least one surviving post containing the contract address. Those 461 tokens: 2x-in-1h 22-43% vs 6-25%
  at matched inflow; graduation 20% vs 4%. Hold-1h mean +23% but median -41%, win rate 21%, mean without the 5 best
  trades -8.5%, bootstrap 95% CI -8%..+71%. Exit grid on the 461: no take-profit + stop at -15%, 6h: +25.9%
  (w3 +21.8%, w4 +29.8%), win rate 3.5%: a lottery profile carried by a handful of very large winners.
  FIRST POSITIVE LEAD, NOT A RESULT: small sample, fails the "positive without top 5" gate on hold-1h, and X search
  only shows posts that still exist (callers delete posts about tokens that died => survivorship bias in our favour).
  Needs: full-sample pull, per-author track records, and a live forward test where posts are captured before deletion.

## 2026-12-14: X mentions, full sample (60,000 random active tokens, w1-w4, ~$9 of X data)
- 3,785 tokens (6.3%) had a surviving post with the contract address before the 5-minute snapshot.
- The small-sample lead did NOT replicate. Hold 1h: -7.2% mean (95% CI -12.8%..-0.8%), negative in all four windows
  (-4.6%..-12.1%), median -43%. w4 went from +38% on 234 tokens to -5.9% on 1,102: the first result was luck.
- Exit grid on the 3,785: best rule -1.8% (no TP, no stop, 15 min); the rule that looked best on the sample
  (no TP, stop -15%, 6h) is negative. Nothing positive across windows.
- X posts do carry information: 2x-in-1h 27.7% vs 10.1%, graduation 15.5% vs 3.8%, and loss -7% vs -18% for
  unposted tokens. Posts by accounts with >= 10k followers: +7.5% mean on 375 tokens but -10.7% without the top 5.
  Informative, not profitable, and this is WITH survivorship bias in its favour.

## Status against docs/GATES.md
No strategy reached Phase 1 testing: nothing was positive on TRAIN, so the TEST windows (w5-w7) were never used
for strategy evaluation. Per the gates, no bot is built on these hypotheses.

## 2026-12-14: combined model and close-out
- research/combined_model.py (gradient-boosted trees, leave-one-window-out, 5m features -> net 1h return):
  top 1% picks +3.2% / -3.2% / +0.1% / +0.9% by held-out window (fees only); top 0.1% picks (156-423 per window)
  +24.8% / -0.2% / +1.4% / +9.5% with negative medians. About +7% over 1,136 trades, below the +10% gate. Not pursued.
- Project closed. Summary in REPORT.md. Test windows w5-w7 never used for strategy evaluation.
- Raw extracts live in gs://memecoin-signals-517718-research and BigQuery dataset `research` (Google Cloud free
  trial, ends 2027-03-15; they disappear with it). Everything can be re-extracted from the free public dataset.
