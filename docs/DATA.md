# Data sources

## Primary: Token Terminal pump.fun community dataset on BigQuery (free)
- Project `memecoin-signals-517718` (Google Cloud free trial, hola@mabtec.io), linked dataset `pumpfun`
  (Analytics Hub listing `solana_ecosystem_by_token_terminal/pumpfun`). Covers 2024-04-26 onward, updated daily.
- Safety: `~/.bigqueryrc` sets `--maximum_bytes_billed` (200 GB per query); $50 budget alert on the billing account.
  Always dry-run first. Never click "Upgrade" on the billing account without the owner's say-so.
- Our tables: `research.trades` (7 windows, bonding curve only), `research.launches` (all history), `research.migrations`.
- Exports: `gs://memecoin-signals-517718-research/{trades/w1..w7,launches,migrations}` -> `research/ingest_bq.py`.

Windows (last day of each = outcome runway only):
w1 2025-07-07..07-22 | w2 2025-10-01..10-16 | w3 2026-01-01..01-16 | w4 2026-02-01..02-16 (TRAIN)
w5 2026-06-08..06-23 | w6 2026-08-10..08-25 | w7 2026-11-16..12-01 (TEST)

Known structure changes to respect:
- Since mid-2026 some tokens are USDC-quoted (sol_amount = 0); excluded from the SOL exports, to be studied separately.
- "Mayhem mode" tokens (flag `mayhem`) are ~45% of Nov 2026 launches and behave differently; always split results by it.
- Trades here stop at graduation. Post-graduation prices need the PumpSwap tables (AMM_*), not yet extracted.

## Other
- X/Twitter: twitterapi.io (research only), key outside the repo. See research/social.py.
- Bitquery: quote requested 2026-12-14 as a backup; sample files only.
