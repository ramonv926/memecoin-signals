# Pass/fail gates (fixed before any results are seen)

A strategy moves to the next phase only if it passes every gate of the current phase.
Failing any gate stops it; we do not loosen gates after seeing results.

## Phase 1: Backtest (historical windows)
Signals and parameters are chosen on TRAIN windows only, then judged on TEST windows they never saw.

| Gate | Requirement (TEST windows, all costs on) |
|---|---|
| Sample size | >= 300 trades across test windows |
| Edge | Average return per trade >= +10% after fees, slippage, tx costs and 3 s delay |
| Robustness | Positive total PnL in at least 2 of the market conditions tested, and in the most recent window (Nov 2026) |
| Not one lucky hit | PnL stays positive after removing the 5 best trades |
| Survivable | Max drawdown <= 50% of starting bankroll ($100 sim) |
| Delay stress | Still positive with 10 s execution delay |
| Cost stress | Still positive with fees +50% |

## Phase 2: Paper trading (live, no money, ~2 weeks)
| Gate | Requirement |
|---|---|
| Matches backtest | Average return per trade >= half of the backtest's TEST value |
| Fill realism | Simulated fills within the slippage assumed in backtests |
| Uptime | Bot ran >= 95% of the period without manual help |

## Phase 3: Live with $100
| Gate | Requirement |
|---|---|
| Hard stop | Bot stops itself if the account drops 40% from its peak |
| Review | After 2 weeks, real results compared with paper results before adding any money |

Train windows: Jul 7–20 2025, Oct 1–14 2025, Jan 1–14 2026, Feb 1–14 2026.
Test windows: Jun 8–21 2026, Aug 10–23 2026, Nov 16–29 2026.
