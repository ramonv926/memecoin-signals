"""Load one research window exported from BigQuery (Token Terminal pump.fun dataset) into DuckDB.

Source layout (see docs/DATA.md):
  DIR/<window>/*.parquet   bonding-curve trades: ts, slot, txi, ixi, mint, wallet, is_buy, sol, tokens, vsol, vtok, mayhem
  DIR/launches/*.parquet   every pump.fun launch since 2024: created_ts, mint, creator, name, symbol, uri
  DIR/migrations/*.parquet mint, migrated_ts

Tables written: trades, launches (this window only), launches_all, migrations.
price_sol is the post-trade spot price from the curve's virtual reserves.
The last day of each window is kept only as outcome runway: launches are taken from [start, end - 1 day).

Usage: python research/ingest_bq.py --dir ~/data/bq --window w7 --start 2026-11-16 --end 2026-12-01 --db w7.duckdb
"""
import argparse
import duckdb

ap = argparse.ArgumentParser()
ap.add_argument("--dir", required=True); ap.add_argument("--window", required=True)
ap.add_argument("--start", required=True); ap.add_argument("--end", required=True)
ap.add_argument("--db", required=True); ap.add_argument("--tmp", default="/home/claude/data/tmp")
a = ap.parse_args()
con = duckdb.connect(a.db)
con.sql(f"set temp_directory='{a.tmp}'; set memory_limit='5GB'; set preserve_insertion_order=false; set threads=2")
con.sql(f"""create or replace table trades as
  select ts::timestamp ts, slot::ubigint slot, txi, ixi, mint, wallet,
         case when is_buy then 'buy' else 'sell' end side, sol, tokens,
         vsol / vtok as price_sol, null::double as usd, mayhem
  from read_parquet('{a.dir}/{a.window}/*.parquet') order by mint, ts, slot, txi, ixi""")
con.sql(f"""create or replace table launches_all as
  select mint, any_value(creator) creator, min(created_ts)::timestamp created_ts,
         any_value(name) name, any_value(symbol) symbol, any_value(uri) uri
  from read_parquet('{a.dir}/launches/*.parquet') group by 1""")
con.sql(f"""create or replace table launches as select * from launches_all
  where created_ts >= '{a.start}' and created_ts < timestamp '{a.end}' - interval 1 day""")
con.sql(f"create or replace table migrations as select mint, migrated_ts::timestamp migrated_ts from read_parquet('{a.dir}/migrations/*.parquet')")
for t in ["trades", "launches", "launches_all", "migrations"]:
    print(t, con.sql(f"select count(*) from {t}").fetchall()[0][0])
