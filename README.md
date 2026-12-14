# memecoin-signals

**Status: closed (14 Dec 2026). Negative result.** No tested rule for buying pump.fun tokens after launch made money.
Read [REPORT.md](REPORT.md) for the full summary and [docs/FINDINGS.md](docs/FINDINGS.md) for every number.
`backtest/` holds an early simulator that was superseded by `research/exit_grid.py` and was not used for the reported results.
Nothing here is investment advice.


Research → backtest → paper trade → live pipeline for pump.fun (Solana) memecoin signals.

## Layout
- `research/ingest.py` — loads Bitquery Data Store Parquet (pump.fun trades, PumpSwap trades, creations/migrations) into DuckDB with normalized `trades`, `launches`, `migrations` tables.
- `research/features.py` — per-token feature snapshots at N minutes after launch (strict no-lookahead) and post-entry outcomes.
- `backtest/sim.py` — event-driven backtest: entry filter on features, exit rules on the real trade path, bonding-curve slippage, fees, tx costs, execution delay, capital limits.
- `backtest/strategies/*.json` — strategy definitions.

## Rules of the research
1. No lookahead: features only use data at or before decision time.
2. Out-of-sample: signals are chosen on earlier periods and judged on later, unseen periods.
3. Costs always on: fees, slippage, delay. Results without costs are not reported.
4. Pass/fail gates are fixed before testing (see docs once defined).

## Run
```
pip install duckdb pyarrow pandas
python research/ingest.py --data /path/to/bitquery --db research.duckdb
python research/features.py --db research.duckdb --minutes 2 5 15 30 --delay 3
python backtest/sim.py --db research.duckdb --strategy backtest/strategies/example.json
```
