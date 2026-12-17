from functools import lru_cache
from typing import Literal

from pydantic import SecretStr, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Bringit API"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = False
    # Start even if the DB revision differs from the code (e.g. an older branch).
    skip_schema_check: bool = False
    cors_origins: list[str] = ["http://localhost:5173"]

    db_host: str = "localhost"
    db_port: int = 3306
    db_user: str
    db_password: str
    db_name: str

    jwt_secret_key: SecretStr
    access_token_expire_minutes: int = 15
    refresh_token_expire_hours: int = 24

    @computed_field
    @property
    def database_url(self) -> URL:
        # URL.create escapes special characters in the password safely.
        return URL.create(
            drivername="mysql+pymysql",
            username=self.db_user,
            password=self.db_password,
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
