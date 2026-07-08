from pydantic_settings import BaseSettings, SettingsConfigDict


class AssistantSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    service_name: str = "incident-assistant-api"
    incident_assistant_port: int = 8004
    llm_provider: str = "claude"
