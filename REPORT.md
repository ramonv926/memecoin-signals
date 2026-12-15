# Can public on-chain signals predict pump.fun pumps? A negative result

Date: 14 December 2026. Author: Ramon Vallarino (MABTEC), research run with Claude.
Status: closed. No tested strategy made money. No trading bot was built.

This report is written so that people and language models can check what was tested, how, and what the numbers were.
Short version: buying pump.fun tokens after launch with a few seconds of delay lost money under every rule we tried,
including copying historically "smart" wallets and following early X (Twitter) posts.

## 1. Question

Is there a rule-based, automatable signal that finds pump.fun (Solana) memecoins likely to go up, good enough to
(a) trade with a small account and (b) sell as a signal service?

Pass/fail gates were written before looking at results (docs/GATES.md): at least 300 out-of-sample trades, average
return per trade of +10% or more after costs, positive without the 5 best trades, positive in at least two market
conditions and in the most recent window.

## 2. Data

Source: Token Terminal's pump.fun community dataset on Google BigQuery (free; covers 26 April 2024 onward; decoded
bonding-curve trades, token creations, graduations, PumpSwap trades). Extracted for seven two-week windows chosen to
cover different market conditions:

| Window | Dates | Role | Market context |
|---|---|---|---|
| w1 | 7-21 Jul 2025 | train | memecoins hot, BTC rising |
| w2 | 1-15 Oct 2025 | train | BTC all-time high, then 10 Oct crash |
| w3 | 1-15 Jan 2026 | train | pump.fun volume peak |
| w4 | 1-15 Feb 2026 | train | BTC at 15-month low |
| w5 | 8-22 Jun 2026 | test (unused) | very low activity |
| w6 | 10-24 Aug 2026 | test (unused) | revival |
| w7 | 16-30 Nov 2026 | test (unused) | most recent |

Size: about 577 million trades (249M on the bonding curve, 328M on PumpSwap), about 2.6 million token launches in
the windows, plus all 26 million launches since 2024 for creator history. X data: twitterapi.io search for posts
containing each token's contract address.

All strategy selection used w1-w4 only (1,138,346 regular tokens). Nothing was positive there, so w5-w7 were never
used to evaluate a strategy. Only base rates were computed on them.

## 3. Method and safeguards

- No lookahead: features use trades at or before the decision time. Wallet and creator histories use only outcomes
  already known at that time.
- Realistic entry: buy 3 seconds after the signal at the current pool price (not at a later trade's price).
- Costs: 1.25% pump.fun fee per side. Hold-return tables use fees only (factor 0.9752). Path simulations and wallet
  tests also include slippage and network fees for a 0.1 SOL position (factor 0.96).
- Outliers: price multiples capped at 100x in averages.
- Exits in path simulations fill 3 seconds after the trigger.

Data problems found and fixed during the work (worth knowing if you reproduce this):
1. PumpSwap is permissionless. Tiny side pools (for example 0.003 SOL of liquidity) quote absurd prices; one produced
   a fake 127,000x. Fix: keep only PumpSwap trades after the token's own graduation, in pools with at least 1 SOL.
2. Taking the entry price from "the next trade after the signal" is wrong when that trade is hours later. Fix: enter
   at spot at signal time + delay.
3. Since mid-2026 some tokens are USDC-quoted (18% of November 2026 trades) and about 45% of November 2026 launches
   are "mayhem mode" tokens. Both were kept out of the main analysis.

## 4. Base rates

Buying every token 5 minutes after launch and selling one hour later, after fees:

| Window | Tokens | Hit 2x within 1h | Hit 5x within 24h | Graduated later | Average return at 1h |
|---|---|---|---|---|---|
| Jul 2025 | 156,465 | 1.8% | 0.6% | 0.6% | -4.7% |
| Oct 2025 | 200,449 | 1.1% | 0.4% | 0.4% | -4.2% |
| Jan 2026 | 357,947 | 1.2% | 0.4% | 0.5% | -3.3% |
| Feb 2026 | 423,485 | 1.4% | 0.5% | 0.6% | -2.8% |
| Jun 2026 (regular) | 222,469 | 1.4% | 0.5% | 0.7% | -3.6% |
| Aug 2026 (regular) | 368,644 | 1.8% | 0.6% | 0.8% | -2.5% |
| Nov 2026 (regular) | 193,274 | 2.1% | 0.8% | 0.9% | -5.6% |

In most 2026 windows about 60% of tokens never trade again after minute 5.

## 5. What was tested and what happened (train windows)

### 5.1 Single characteristics at the 5-minute mark, hold 1 hour
25+ features: buyers, sellers, SOL in/out, bundled first-block buys, developer buys and sells, holder concentration,
bonding-curve progress, price run-up, activity in the last minute, creator's launch and graduation history.
- No feature decile had a positive average return. The "best" deciles are dead tokens that lose only the fees (-2.5%).
- The most active tokens are the worst: among 94,151 tokens with 30+ buyers that were still trading, the top fifth
  by net inflow (over 16 SOL) or price run-up (over 1.8x) lost about 33% in the next hour (-30% to -37% by window),
  even though 26% of them touched 2x.

### 5.2 Other entry times
Among tokens still trading at the snapshot, average 1-hour return: -6.0% (1 min), -9.9% (15 min), -5.9% (60 min),
-4.5% (6 hours). No feature quintile was positive at any entry time.

### 5.3 Exit rules
94,151 active tokens at minute 5, real trade paths, 72 combinations of take-profit (1.3x to none), stop-loss
(-15% to none) and time limit (15 min, 1 h, 6 h).
- Best: take profit +30%, stop -15%, 15 minutes: -7.2% per trade (-7.0% to -7.5% by window).
- Worst: hold 6 hours with no exits: -22.5%.
- Exits reduce the loss. None makes it positive.

### 5.4 Copying wallets
24.9 million first buys by wallets in a token's first 30 minutes.
- Copying any early buyer 3 seconds later and selling after 1 hour: -25% to -29%.
- Track records persist: for wallets with 20+ resolved earlier buys (14.1M buys), copiers of the worst prior decile
  lose 44.7%, copiers of the best prior decile lose 13.8%, monotonic in between.
- Even wallets whose earlier picks averaged over +10% for a copier, with 50+ picks (8,187 wallets, 389,719 buys):
  -12.2% for the copier, median -35% to -53%, negative in all four windows.

### 5.5 Copying a good wallet's exit too
Buy 3 seconds after the wallet buys, sell 3 seconds after it sells (6-hour cap). 816,988 trades: -5.2% average
(-4.6% to -5.5% by window). Stricter wallet selection did not help (-5.0%). These wallets hold for a median of about
45 seconds: they are scalping bots, and a copier 3 seconds behind pays more in costs than they earn.

### 5.6 Buying graduated tokens after a deep fall
First fall of 50%, 70%, 85% or 95% from the post-graduation peak, pool of at least 5 SOL, about 1,000 to 3,800
events per window and depth. Negative at 1 h, 6 h and 24 h in every window and depth except one cell (Oct 2025,
-50%, 1 h: +4%). 24-hour average -5% to -43%. After a 50% fall, 83-88% of tokens halve again.

### 5.7 Early X (Twitter) posts
A first sample of 6,000 active tokens looked positive: the 461 tokens with a post in their first 5 minutes averaged
+23% at 1 hour, and +25.9% with a -15% stop and no take-profit. It did not replicate:
- Full sample: 60,000 random active tokens across w1-w4; 3,785 (6.3%) had a surviving post with the contract address
  before minute 5.
- Hold 1 hour: -7.2% average (95% interval -12.8% to -0.8%), negative in all four windows, median -43%.
  February 2026 went from +38% on 234 tokens to -5.9% on 1,102.
- Best of 72 exit rules: -1.8%.
- Posts do carry information: 27.7% of these tokens hit 2x within the hour versus 10.1% without posts; 15.5%
  graduated versus 3.8%; they lose 7% instead of 18%. Informative, not profitable.
- Posts by accounts with 10,000+ followers: +7.5% on 375 tokens, but -10.7% without the 5 best trades.
- Bias note: historical X search only returns posts that still exist. Deleted posts about dead tokens are missing,
  which favours the signal. It still lost.

### 5.8 All features combined (gradient-boosted trees, leave-one-window-out)
Model trained on three windows, applied to the fourth, predicting net 1-hour return from the 5-minute snapshot.

| Held-out window | Top 1% picks: average 1h return | Top 0.1% picks: n, average, median |
|---|---|---|
| Jul 2025 | +3.2% | 156, +24.8%, -88.0% |
| Oct 2025 | -3.2% | 200, -0.2%, -3.2% |
| Jan 2026 | +0.1% | 357, +1.4%, -3.4% |
| Feb 2026 | +0.9% | 423, +9.5%, -42.3% |

The top 1% is roughly break-even before slippage and network fees (which cost about another 1.5%). The top 0.1%
averages about +7% over 1,136 trades with a negative median and one window at zero: below the +10% gate and
carried by a few large winners. This is the closest thing to an edge found, and it does not pass.

### 5.9 Not tested or not conclusive
- Mayhem-mode tokens: base rate positive in August 2026 (+3.8% at 1h), negative in June and November. Unstable.
- USDC-quoted tokens.
- Entries in the first seconds (sniping). This is where the data suggests profits go, and it is a speed and
  infrastructure contest, not a signal problem.
- Providing liquidity on Meteora DLMM (the "Evil Panda" strategy, docs/HYPOTHESES.md). Needs different data.
- Majors: funding-rate carry and trend-following were discussed, not tested.

## 6. Conclusions

1. After launch, the average buyer on pump.fun loses at every horizon reachable with a 3-second delay. Selection on
   public on-chain data changes how much is lost, not the sign.
2. Popular signals (many buyers, strong inflow, rising price, well-distributed holders, "smart money" buys) mark the
   worst entries, not the best. They raise the chance of a 2x and lower the average return at the same time.
3. Wallet track records are real and persistent, and still not copyable at a profit. The wallets that look good
   are scalpers whose edge is being first.
4. Small samples mislead: a +23% signal on 461 tokens became -7% on 3,785.
5. Under the gates set in advance, nothing qualified for out-of-sample testing. No bot, no signal service.
6. Follow-up (Dec 15, 2026), `research/search_rules.py`: brute-force search of 21,612 rules (every feature and every
   pair of features in quintiles, x six exits: hold 1h, hold 6h, take-profit 1.25/1.5/2/3x within 1h), 0.96 round-trip
   cost. Zero rules were positive in all four train windows; the best lost about 3.6% per trade. 10 were positive on
   average, about what chance gives from that many tries.
7. Final held-out test (Dec 15, 2026), `research/final_test.py`, gate written in the script before running: the
   combined model trained on all train windows, top 0.1% of picks, 1h hold, 0.96 cost. June +19.7% (n=222),
   August +9.9% (n=368), Nov-Dec -37.8% (n=193). Pooled +0.9% per trade, 95% CI -15.7% to +21.0%, median trade
   about -45%. FAIL. The test windows w5-w7 are now used and should not be reused for selection.

## 7. Limits of this study

- Two-week windows, pump.fun only, tokens launched July 2025 to February 2026 for all strategy tests.
- Position size 0.1 SOL; 3-second delay assumed. Faster execution was not studied.
- X data misses deleted posts and suspended accounts; only posts containing the contract address were counted.
- Feature set is on-chain trades and creator history; no Telegram, no image or name analysis, no holder data beyond
  trades on pump.fun and PumpSwap.
- One researcher, one day. Code is in this repository so the numbers can be re-derived.

## 8. Cost

About $10 of X data (twitterapi.io). $0 on Google BigQuery (about 500 GB scanned, inside the monthly free tier).
No trading capital was used.

## 9. Reproduce

- Data: subscribe to the Analytics Hub listing `solana_ecosystem_by_token_terminal/pumpfun` on BigQuery, then follow
  docs/DATA.md (extraction queries are described there; cap query bytes and dry-run first).
- Pipeline: `research/ingest_bq.py` -> `research/features.py` -> `research/rank_features.py`,
  `research/exit_grid.py`, `research/wallet_follow.py`, `research/mirror_exit.py`, `research/dip_graduated.py`,
  `research/social_sample.py`, `research/combined_model.py`.
- Saved results: `results/` (feature rankings per entry time, the 94,151 active tokens with features and outcomes,
  dip events, X mention counts for 60,000 tokens, IDs and engagement counts of the 5,014 X posts found (no text or usernames), combined-model table).
- Full log with every number: docs/FINDINGS.md.
