from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    app_env: str = "development"
    snapshot_dir: str = "./snapshots"
    smtp_host: str | None = None
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_from_email: str | None = None
    smtp_use_ssl: bool = False
    smtp_starttls: bool = True
    app_base_url: str | None = None
    api_base_url: str = "http://localhost:8000"
    auth_secret: SecretStr | None = None
    auth_issuer: str | None = None
    auth_audience: str | None = None
    google_client_id: str | None = None
    auth_token_ttl_seconds: int = Field(default=3600, ge=60, le=86400)
    browser_worker_concurrency: int = Field(default=2, ge=1)
    browser_restart_after_checks: int = Field(default=50, ge=1)
    worker_job_timeout_seconds: int = Field(default=60, ge=1)
    job_max_attempts: int = Field(default=5, ge=1)
    job_retry_base_seconds: float = Field(default=5, gt=0)
    job_retry_max_seconds: float = Field(default=300, gt=0)
    domain_min_delay_seconds: float = Field(default=1, gt=0)
    email_worker_poll_seconds: float = Field(default=30, gt=0)
    email_max_attempts: int = Field(default=5, ge=1)
    email_retry_base_seconds: float = Field(default=5, gt=0)
    email_retry_max_seconds: float = Field(default=300, gt=0)

    @model_validator(mode="after")
    def validate_retry_bounds(self) -> "Settings":
        if self.job_retry_max_seconds < self.job_retry_base_seconds:
            raise ValueError("job retry cap must be at least the base delay")
        if self.email_retry_max_seconds < self.email_retry_base_seconds:
            raise ValueError("email retry cap must be at least the base delay")
        return self


settings = Settings()
