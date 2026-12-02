from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_name: str = "nexora-demo-commerce"
    app_env: str = "local"
    app_version: str = "1.0.0"
    database_url: str = "sqlite:///./data/commerce.db"
    admin_faults_enabled: bool = True
    otel_service_name: str = "nexora-demo-commerce"
    otel_exporter_otlp_endpoint: str | None = None

settings = Settings()
