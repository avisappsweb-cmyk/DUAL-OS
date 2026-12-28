from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    app_secret_key: str = "development-only-secret-change-before-production"
    database_url: str = "sqlite:///./aibios.db"
    redis_url: str = "redis://localhost:6379/0"
    rate_limit_storage_uri: str = "memory://"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    web_origins: str = "http://localhost:5173,capacitor://localhost,http://localhost,https://localhost"
    access_token_minutes: int = 60
    encryption_key: str = ""
    storage_dir: str = "./storage"
    ai_provider: str = "none"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-3-5-sonnet-latest"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-1.5-pro"
    langgraph_enabled: bool = True
    livekit_url: str = ""
    livekit_api_key: str = ""
    livekit_api_secret: str = ""
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from_number: str = ""
    twilio_voice_url: str = ""
    allow_call_recording: bool = False
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"
    celery_task_always_eager: bool = False

    @property
    def origins(self) -> list[str]:
        return [origin.strip() for origin in self.web_origins.split(",") if origin.strip()]

    @property
    def secure_cookies(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
