"""DuckDB execution engine building mart_saas_mrr_monthly and NRR/cohort views."""

from __future__ import annotations

from pathlib import Path
from typing import Dict
import duckdb
import pandas as pd

SQL_PATH = Path(__file__).resolve().parent.parent / "sql" / "build_mrr_spine.sql"


def build_saas_mart(
    tables: Dict[str, pd.DataFrame],
    db_path: str = ":memory:",
    sql_path: Path = SQL_PATH,
) -> duckdb.DuckDBPyConnection:
    """Load SaaS tables into DuckDB, execute MRR spine & waterfall SQL, return connection."""
    con = duckdb.connect(db_path)
    for name, df in tables.items():
        con.register(f"tmp_{name}", df)
        con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM tmp_{name}")
        con.unregister(f"tmp_{name}")
    con.execute(Path(sql_path).read_text(encoding="utf-8"))
    return con
