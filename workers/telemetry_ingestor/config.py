from pydantic_settings import BaseSettings, SettingsConfigDict


class IngestorSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    redpanda_bootstrap_servers: str = "localhost:9092"
    telemetry_batch_size: int = 100
    telemetry_flush_interval_seconds: int = 2
    clickhouse_database: str = "observability"
