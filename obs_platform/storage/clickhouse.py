"""ClickHouse client and query helpers."""

from pathlib import Path
from typing import Any

import clickhouse_connect

from obs_platform.config import get_settings
from obs_platform.utils.retry import retry_sync

_client: clickhouse_connect.driver.Client | None = None


def get_client() -> clickhouse_connect.driver.Client:
    global _client
    if _client is None:
        settings = get_settings()
        _client = clickhouse_connect.get_client(
            host=settings.clickhouse_host,
            port=settings.clickhouse_port,
            username=settings.clickhouse_user,
            password=settings.clickhouse_password or None,
            database=settings.clickhouse_database,
        )
    return _client


def ensure_schema() -> None:
    init_sql = Path(__file__).resolve().parents[2] / "configs" / "clickhouse" / "init.sql"
    sql = init_sql.read_text()
    settings = get_settings()
    client = clickhouse_connect.get_client(
        host=settings.clickhouse_host,
        port=settings.clickhouse_port,
        username=settings.clickhouse_user,
        password=settings.clickhouse_password or None,
    )

    def _run():
        for statement in sql.split(";"):
            stmt = statement.strip()
            if stmt:
                client.command(stmt)

    retry_sync(_run, max_attempts=5, delay=2.0)
    global _client
    _client = None  # reset so next get_client() picks up observability database


def query(sql: str, parameters: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    client = get_client()
    result = client.query(sql, parameters=parameters or {})
    columns = result.column_names
    return [dict(zip(columns, row)) for row in result.result_rows]


def insert_rows(table: str, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    client = get_client()
    columns = list(rows[0].keys())
    data = [[row.get(c) for c in columns] for row in rows]
    client.insert(table, data, column_names=columns)
