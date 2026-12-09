from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    app_env: str = "development"
    snapshot_dir: str = "./snapshots"
    auth_secret: SecretStr | None = None
    auth_issuer: str | None = None
    auth_audience: str | None = None


settings = Settings()