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
