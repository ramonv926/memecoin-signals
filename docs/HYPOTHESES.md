# External hypotheses register

Our own signals are found data-first: every feature is measured and ranked by the data, with no
outside strategy shaping which features we build or how we rank them.

Strategies from other people live here, separately, and are treated as claims to test:
1. Written down exactly as stated BEFORE testing (no reinterpretation after seeing results).
2. Tested on the same held-out TEST windows with the same gates (docs/GATES.md).
3. No parameter tuning to rescue them. If it only works after tweaking, it fails.
4. Popularity is not evidence. Widely shared filters are likely crowded and their edge competed away.

| ID | Source | Status |
|---|---|---|
| H1 | EvilPanda DLMM strategy (X post, 2025-12-25) | Registered, not tested. Needs Meteora DLMM data. |

## H1: EvilPanda DLMM fee harvest (as stated)
Source: https://x.com/evilpanda/status/2004311197995446725

Type: one-sided SOL liquidity on Meteora DLMM, earning swap fees during a dump, selling accumulated tokens on the bounce.

Selection
- DexScreener: market cap >= $250k and 24h volume >= $1,000,000; sorted by age
- Has a picture/profile
- GMGN: fees > 30, phishing < 30%, bundling < 60%, insiders < 10%, top10 < 30%

Entry
- 15-minute chart: price breaks above Supertrend (default settings)
- Open one-sided SOL DLMM position, 80/100/125 bin pool, range -86% to -94% below price

Exit (confluence of at least 2, on 15-minute closes)
- RSI(2) close > 90 AND close above upper Bollinger Band, OR
- RSI(2) close > 90 AND first green MACD histogram bar

Sizing: portfolio split into >= 6 positions. No new positions after 6pm.

Test notes
- Price-based parts (filters, Supertrend, RSI, BB, MACD, accumulation along the range) are testable from trades/OHLCV.
- Fee income depends on competing liquidity in the same bins; estimate it conservatively and report results with and without fees.
- Rug risk: positions where the token never recovers must stay in the sample (no survivorship filtering).
