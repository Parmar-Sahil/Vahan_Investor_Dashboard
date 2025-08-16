import os
import duckdb
import pandas as pd
from typing import Optional

DB_PATH = os.environ.get("VAHAN_DB_PATH", ":memory:")

def get_con():
    # DuckDB works well for OLAP-like queries and can read CSV/Parquet directly.
    return duckdb.connect(DB_PATH)

def load_csv_to_table(csv_path: str, table_name: str = "registrations"):
    con = get_con()
    con.execute(f"CREATE TABLE IF NOT EXISTS {table_name} AS SELECT * FROM read_csv_auto('{csv_path}')")
    # If table exists, we can instead replace/insert:
    # con.execute(f"DELETE FROM {table_name}")
    # con.execute(f"INSERT INTO {table_name} SELECT * FROM read_csv_auto('{csv_path}')")
    return con

def query(sql: str, params: Optional[tuple] = None) -> pd.DataFrame:
    con = get_con()
    if params:
        df = con.execute(sql, params).df()
    else:
        df = con.execute(sql).df()
    return df
