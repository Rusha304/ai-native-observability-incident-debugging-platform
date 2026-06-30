from pydantic_settings import BaseSettings, SettingsConfigDict


class PaymentSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    service_name: str = "payment-service"
    port: int = 8002
    payment_service_port: int = 8002

    @property
    def listen_port(self) -> int:
        return self.payment_service_port or self.port
