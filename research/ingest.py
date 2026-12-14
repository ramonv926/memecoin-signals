"""Load Bitquery Data Store Parquet files into one DuckDB research database.

Produces normalized tables:
  trades(ts, slot, sig, mint, wallet, side, sol, tokens, usd, price_sol, venue)
  launches(mint, creator, created_ts, name, symbol, uri)
  migrations(mint, migrated_ts)

Usage:
  python research/ingest.py --data DIR --db research.duckdb
DIR is expected to contain the Bitquery layout:
  solana/dex_trades/pumpfun/*.parquet
  solana/dex_trades/pumpswap/*.parquet        (optional)
  solana/pumpfun_creation_migrations/*.parquet
"""
import argparse
import os

import duckdb

WSOL = "So11111111111111111111111111111111111111112"
NATIVE_SOL = "11111111111111111111111111111111"
SOLS = f"('{WSOL}','{NATIVE_SOL}')"


def trades_sql(glob: str, venue: str) -> str:
    # Bitquery convention: Trade_Buy_* is what the signer received, Trade_Sell_* what they gave.
    # A token buy therefore has SOL on the Sell side.
    return f"""
    select
      Block_Time::timestamp                         as ts,
      Block_Slot::ubigint                           as slot,
      Transaction_Signature                         as sig,
      case when Trade_Sell_Currency_MintAddress in {SOLS}
           then Trade_Buy_Currency_MintAddress else Trade_Sell_Currency_MintAddress end as mint,
      Transaction_Signer                            as wallet,
      case when Trade_Sell_Currency_MintAddress in {SOLS} then 'buy' else 'sell' end as side,
      case when Trade_Sell_Currency_MintAddress in {SOLS}
           then try_cast(Trade_Sell_Amount as double) else try_cast(Trade_Buy_Amount as double) end as sol,
      case when Trade_Sell_Currency_MintAddress in {SOLS}
           then try_cast(Trade_Buy_Amount as double) else try_cast(Trade_Sell_Amount as double) end as tokens,
      greatest(coalesce(Trade_Buy_AmountInUSD,0), coalesce(Trade_Sell_AmountInUSD,0)) as usd,
      '{venue}'                                     as venue
    from read_parquet('{glob}', union_by_name=true)
    where coalesce(Transaction_Result_Success,'true') in ('true','1')
      and (Trade_Sell_Currency_MintAddress in {SOLS} or Trade_Buy_Currency_MintAddress in {SOLS})
    """


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--db", default="research.duckdb")
    a = ap.parse_args()
    con = duckdb.connect(a.db)
    con.sql("set preserve_insertion_order=false")

    parts = []
    for venue, sub in [("pump", "solana/dex_trades/pumpfun"), ("pumpswap", "solana/dex_trades/pumpswap")]:
        d = os.path.join(a.data, sub)
        if os.path.isdir(d) and any(f.endswith(".parquet") for f in os.listdir(d)):
            parts.append(trades_sql(os.path.join(d, "*.parquet"), venue))
    con.sql(f"""create or replace table trades as
        select *, sol / nullif(tokens,0) as price_sol from ({' union all '.join(parts)})
        where tokens > 0 and sol > 0 order by mint, ts, slot""")

    cm = os.path.join(a.data, "solana/pumpfun_creation_migrations/*.parquet")
    con.sql(f"""create or replace table launches as
        select Pool_Market_BaseCurrency_MintAddress mint, any_value(Transaction_Signer) creator,
               min(Block_Time::timestamp) created_ts, any_value(Pool_Market_BaseCurrency_Name) name,
               any_value(Pool_Market_BaseCurrency_Symbol) symbol, any_value(Pool_Market_BaseCurrency_Uri) uri
        from read_parquet('{cm}', union_by_name=true)
        where Instruction_Program_Method like 'create%' and Transaction_Result_Success = 1
        group by 1""")
    con.sql(f"""create or replace table migrations as
        select Pool_Market_BaseCurrency_MintAddress mint, min(Block_Time::timestamp) migrated_ts
        from read_parquet('{cm}', union_by_name=true)
        where Instruction_Program_Method like 'migrate%' and Transaction_Result_Success = 1
        group by 1""")
    for t in ["trades", "launches", "migrations"]:
        print(t, con.sql(f"select count(*) from {t}").fetchall()[0][0])


if __name__ == "__main__":
    main()
