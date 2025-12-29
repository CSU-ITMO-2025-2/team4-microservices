from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    kafka_bootstrap_servers: str = "kafka:9092"
    kafka_topic: str = "ticket-events"
    group_id: str = "notification-service"
    testing: bool = False

    model_config = SettingsConfigDict(env_file=None, case_sensitive=False)


@lru_cache
def get_settings() -> Settings:
    return Settings()
