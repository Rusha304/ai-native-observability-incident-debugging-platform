#!/usr/bin/env python3
"""Export ClickHouse telemetry to data/ for optional Colab analysis."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from obs_platform.storage.clickhouse import get_client

OUTPUT_DIR = ROOT / "data"
TABLES = ["logs", "request_events", "span_events", "anomalies"]


def main():
    OUTPUT_DIR.mkdir(exist_ok=True)
    client = get_client()

    for table in TABLES:
        df = client.query_df(f"SELECT * FROM {table} WHERE timestamp >= now() - INTERVAL 1 HOUR")
        csv_path = OUTPUT_DIR / f"{table}.csv"
        parquet_path = OUTPUT_DIR / f"{table}.parquet"
        df.to_csv(csv_path, index=False)
        try:
            df.to_parquet(parquet_path, index=False)
            print(f"Exported {len(df)} rows from {table} -> {csv_path}, {parquet_path}")
        except Exception:
            print(f"Exported {len(df)} rows from {table} -> {csv_path} (parquet skipped)")


if __name__ == "__main__":
    main()
