"""Load research data exported from BigQuery (Token Terminal pump.fun dataset) into DuckDB.

Source layout (docs/DATA.md):
  DIR/<window>/*.parquet       bonding-curve trades: ts, slot, txi, ixi, mint, wallet, is_buy, sol, tokens, vsol, vtok, mayhem
  DIR/amm/<window>/*.parquet   PumpSwap trades after graduation: ts, slot, mint, wallet, is_buy, sol, tokens, rsol, rtok
  DIR/launches/*.parquet       every pump.fun launch since 2024
  DIR/migrations/*.parquet     mint, migrated_ts

  --common builds common.duckdb once: launches_all (with each creator's launch rank) and migrations.
  --window builds <window>.duckdb: trades (curve + PumpSwap) and launches (this window only).

trades.price_sol = spot price after the trade (SOL reserve / token reserve);
trades.liq_sol   = SOL-side reserve of the constant-product pool at that moment (virtual on the curve),
                   which is what the backtest uses to price slippage on either venue.
The last day of each window is outcome runway: launches are taken from [start, end - 1 day).
"""
import argparse
import os
import duckdb

ap = argparse.ArgumentParser()
ap.add_argument("--dir", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--common", action="store_true")
ap.add_argument("--window"); ap.add_argument("--start"); ap.add_argument("--end")
ap.add_argument("--tmp", default="/home/claude/data/tmp")
a = ap.parse_args()
SET = f"set temp_directory='{a.tmp}'; set memory_limit='5GB'; set preserve_insertion_order=false; set threads=2"

if a.common:
    con = duckdb.connect(os.path.join(a.out, "common.duckdb")); con.sql(SET)
    con.sql(f"""create or replace table launches_all as
      with l as (select mint, any_value(creator) creator, min(created_ts)::timestamp created_ts,
                        any_value(name) name, any_value(symbol) symbol
                 from read_parquet('{a.dir}/launches/*.parquet') group by 1)
      select *, row_number() over (partition by creator order by created_ts) - 1 as creator_prior_launches from l""")
    con.sql(f"create or replace table migrations as select mint, migrated_ts::timestamp migrated_ts from read_parquet('{a.dir}/migrations/*.parquet')")
    print("launches_all", con.sql("select count(*) from launches_all").fetchall()[0][0])

if a.window:
    con = duckdb.connect(os.path.join(a.out, f"{a.window}.duckdb")); con.sql(SET)
    amm = os.path.join(a.dir, "amm", a.window)
    amm_sql = f"""union all
      select ts::timestamp, slot::ubigint, mint, wallet, case when is_buy then 'buy' else 'sell' end, sol, tokens,
             rsol / rtok, rsol, 'amm', false
      from read_parquet('{amm}/*.parquet')""" if os.path.isdir(amm) else ""
    con.sql(f"""create or replace table trades as
      select * from (
        select ts::timestamp ts, slot::ubigint slot, mint, wallet, case when is_buy then 'buy' else 'sell' end side,
               sol, tokens, vsol / vtok as price_sol, vsol as liq_sol, 'pump' venue, mayhem
        from read_parquet('{a.dir}/{a.window}/*.parquet')
        {amm_sql})
      order by mint, ts, slot""")
    # PumpSwap is permissionless: tiny side pools quote meaningless prices. Keep only trades after the token's
    # own graduation, in a pool with real liquidity (the canonical pool starts near 84 SOL).
    con.sql(f"attach '{os.path.join(a.out, 'common.duckdb')}' as common (read_only)")
    con.sql("""delete from trades where venue = 'amm' and (liq_sol < 1
               or not exists (select 1 from common.migrations m where m.mint = trades.mint and m.migrated_ts <= trades.ts))""")
    con.sql(f"""create or replace table launches as
      select mint, any_value(creator) creator, min(created_ts)::timestamp created_ts,
             any_value(name) name, any_value(symbol) symbol, any_value(uri) uri
      from read_parquet('{a.dir}/launches/*.parquet')
      where created_ts >= '{a.start}' and created_ts < timestamp '{a.end}' - interval 1 day group by 1""")
    print(a.window, "trades", con.sql("select venue, count(*) from trades group by 1 order by 1").fetchall(),
          "launches", con.sql("select count(*) from launches").fetchall()[0][0])
