"""Application settings, read from environment variables (see .env.example)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # The repository-root .env is read too, so `cd backend && uvicorn ...` (or `python -m
    # app.seed`) uses the same DATABASE_URL as the rest of the project. Real environment
    # variables always win over both files.
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    app_env: Literal["dev", "test", "staging", "prod"] = "dev"
    app_name: str = "Sanad API"
    log_level: str = "INFO"

    database_url: str = "postgresql+asyncpg://sanad:sanad@localhost:5432/sanad"
    redis_url: str = "redis://localhost:6379/0"

    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    # Payments: the fake provider must never be enabled in production.
    fake_payments_enabled: bool = True
    # HMAC key the fake provider signs its webhooks with (dev/test only).
    fake_payments_webhook_secret: str = "dev-fake-webhook-secret"  # noqa: S105
    # How long stock stays held for an unpaid order.
    reservation_ttl_minutes: int = 30

    # --- Translations (i18n module) ---
    # "none": product texts wait untranslated (buyers see the original);
    # "claude": machine translation through the Claude API (needs ANTHROPIC_API_KEY).
    # Outgoing e-mail: console = written to the log (dev); smtp = a real mail server.
    email_backend: Literal["console", "smtp"] = "console"
    email_from: str = "Sanad <no-reply@sanad.local>"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_starttls: bool = True
    public_web_url: str = "http://localhost:3000"

    # Rate limits (app/core/ratelimit.py). Redis is required when several API processes run.
    rate_limit_enabled: bool = True
    rate_limit_storage: Literal["memory", "redis"] = "memory"
    # Behind the compose reverse proxy: take the client IP from X-Forwarded-For.
    trust_proxy_headers: bool = False
    max_body_bytes: int = 1_000_000  # bigger JSON bodies -> 413 (files go to S3 directly)

    translator: Literal["none", "claude"] = "none"
    anthropic_api_key: str = ""
    translation_model: str = "claude-haiku-5-5"

    # --- Sign-in by phone: one-time codes ---
    # console = the code is only written to the log (dev/test); telegram = Telegram Gateway
    # API (https://core.telegram.org/gateway): Telegram itself delivers the code from its
    # "Verification Codes" account to the user's Telegram app. No own bot is needed.
    phone_otp_sender: Literal["console", "telegram"] = "console"
    telegram_gateway_token: str = ""
    telegram_gateway_url: str = "https://gatewayapi.telegram.org"
    phone_otp_ttl_seconds: int = 300
    phone_otp_resend_seconds: int = 60
    phone_otp_max_attempts: int = 5
    phone_otp_max_per_hour: int = 5

    # --- Payments: test launch ---
    # true = checkout skips payment: the order counts as paid at once (provider "skip",
    # no money moves), goes to the seller and takes stock. Only for test launches;
    # see docs/architecture/09-roadmap.md "pre-production".
    payments_skip_enabled: bool = False

    # --- File storage (media module): any S3; MinIO from compose by default ---
    s3_endpoint_url: str = "http://minio:9000"  # how the API reaches storage
    s3_public_url: str = "http://localhost/media"  # how browsers reach it (proxy /media/)
    s3_bucket: str = "sanad-media"
    s3_access_key: str = ""
    s3_secret_key: str = ""
    s3_region: str = "us-east-1"
    media_max_bytes: int = 10 * 1024 * 1024
    media_upload_ttl_seconds: int = 600

    # Interactive API docs (/api/v1/docs). Off in production unless turned on for testing.
    api_docs_enabled: bool | None = None

    # --- Auth (ADR 0005) ---
    # Ed25519 private key seed, base64url, 32 bytes. Generate one with:
    #   python -c "import secrets,base64;print(base64.urlsafe_b64encode(
    #       secrets.token_bytes(32)).decode())"
    # Empty in dev/test -> a throwaway key per process (access tokens die on restart).
    jwt_signing_key: str = ""
    jwt_key_id: str = "k1"
    jwt_issuer: str = "sanad"
    access_token_ttl_seconds: int = 15 * 60
    session_ttl_days: int = 30
    # Browsers accept Secure cookies on http://localhost, so this stays on in dev too.
    auth_cookie_secure: bool = True
    login_max_failures: int = 5
    login_lock_minutes: int = 15

    @property
    def is_prod(self) -> bool:
        return self.app_env == "prod"

    @property
    def docs_enabled(self) -> bool:
        return self.api_docs_enabled if self.api_docs_enabled is not None else not self.is_prod

    @model_validator(mode="after")
    def _prod_requires_secrets(self) -> "Settings":
        if self.app_env in ("staging", "prod") and not self.jwt_signing_key:
            raise ValueError("JWT_SIGNING_KEY must be set outside dev/test")
        if self.app_env == "prod" and self.fake_payments_enabled:
            raise ValueError("FAKE_PAYMENTS_ENABLED must be false in production")
        if self.app_env in ("staging", "prod") and self.phone_otp_sender == "console":
            raise ValueError("PHONE_OTP_SENDER=console only logs codes: use telegram")
        if self.phone_otp_sender == "telegram" and not self.telegram_gateway_token:
            raise ValueError("TELEGRAM_GATEWAY_TOKEN is required with PHONE_OTP_SENDER=telegram")
        if self.app_env == "prod" and self.rate_limit_storage != "redis":
            raise ValueError("RATE_LIMIT_STORAGE must be redis in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
