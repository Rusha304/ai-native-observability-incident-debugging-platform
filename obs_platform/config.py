"""Shared configuration loaded from environment."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    order_service_port: int = 8001
    payment_service_port: int = 8002
    notification_service_port: int = 8003
    incident_assistant_port: int = 8004
    streamlit_port: int = 8501

    order_service_url: str = "http://localhost:8001"
    payment_service_url: str = "http://localhost:8002"
    notification_service_url: str = "http://localhost:8003"
    incident_assistant_url: str = "http://localhost:8004"

    redpanda_bootstrap_servers: str = "localhost:9092"

    clickhouse_host: str = "localhost"
    clickhouse_port: int = 8123
    clickhouse_user: str = "default"
    clickhouse_password: str = ""
    clickhouse_database: str = "observability"

    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "runbooks"

    prometheus_url: str = "http://localhost:9090"
    grafana_url: str = "http://localhost:3000"

    otel_exporter_otlp_endpoint: str = "http://localhost:4317"

    # "claude" enables Claude API root-cause suggestions (needs
    # ANTHROPIC_API_KEY); "local" uses only the deterministic reasoner.
    llm_provider: str = "claude"
    anthropic_api_key: str = ""
    claude_model: str = "claude-opus-4-8"
    openai_api_key: str = ""
    openai_base_url: str = ""
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1"

    anomaly_detection_interval_seconds: int = 20
    anomaly_lookback_minutes: int = 15
    anomaly_min_event_count: int = 10

    telemetry_batch_size: int = 100
    telemetry_flush_interval_seconds: int = 2

    traffic_default_count: int = 50
    traffic_default_concurrency: int = 5

    payment_default_timeout_seconds: float = 5.0
    downstream_http_timeout_seconds: float = 5.0

    # Payment service transport: "grpc" targets the Go payment service,
    # "http" falls back to the original Python REST implementation.
    payment_transport: str = "grpc"
    payment_grpc_target: str = "localhost:50051"


@lru_cache
def get_settings() -> Settings:
    return Settings()
