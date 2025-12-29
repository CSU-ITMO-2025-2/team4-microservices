from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    db_host: str = Field(default="postgres", alias="DB_HOST")
    db_port: int = Field(default=5432, alias="DB_PORT")
    db_name: str = Field(default="service_hub", alias="DB_NAME")
    db_user: str = Field(default="service_hub", alias="DB_USER")
    db_password: str = Field(default="service_hub", alias="DB_PASSWORD")
    kafka_bootstrap_servers: str = Field(default="kafka:9092", alias="KAFKA_BOOTSTRAP_SERVERS")
    kafka_topic: str = "ticket-events"
    testing: bool = False
    db_echo: bool = False

    model_config = SettingsConfigDict(env_file=None, case_sensitive=False)

    @property
    def database_url(self) -> str:
        if self.testing:
            return "sqlite+aiosqlite:///:memory:"
        return (
            f"postgresql+psycopg_async://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
