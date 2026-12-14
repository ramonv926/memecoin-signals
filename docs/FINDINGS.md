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
