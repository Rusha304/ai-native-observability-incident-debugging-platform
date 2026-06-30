from pydantic_settings import BaseSettings, SettingsConfigDict


class OrderSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    service_name: str = "order-service"
    order_service_port: int = 8001
    payment_service_url: str = "http://localhost:8002"
    notification_service_url: str = "http://localhost:8003"
    downstream_http_timeout_seconds: float = 5.0
