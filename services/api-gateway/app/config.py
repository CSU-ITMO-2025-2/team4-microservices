from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    ticket_service_url: str = "http://ticket-service:8001"
    jwt_secret: str = "devsecret"
    jwt_algorithm: str = "HS256"
    access_token_exp_minutes: int = 60
    request_timeout: float = 10.0
    testing: bool = False

    model_config = SettingsConfigDict(env_file=None, case_sensitive=False)


@lru_cache
def get_settings() -> Settings:
    return Settings()
