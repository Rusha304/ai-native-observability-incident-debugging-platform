from pydantic_settings import BaseSettings, SettingsConfigDict


class AnomalySettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    anomaly_detection_interval_seconds: int = 20
    anomaly_lookback_minutes: int = 15
    anomaly_min_event_count: int = 10
    redpanda_bootstrap_servers: str = "localhost:9092"
