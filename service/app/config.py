"""Application configuration via environment variables with sensible defaults."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Service settings – override any value via env vars or a .env file."""

    # --- Server ---
    host: str = "0.0.0.0"
    port: int = 8000

    # --- PDF limits ---
    max_file_size_bytes: int = 25 * 1024 * 1024  # 25 MB

    # --- Prompt Security API ---
    prompt_security_url: str = "https://eu.prompt.security/api/protect"
    prompt_security_app_id: str = "cc6a6cfc-9570-4e5a-b6ea-92d2adac90e4"
    prompt_security_timeout: float = 10.0  # seconds
    prompt_security_retries: int = 1

    # --- CORS ---
    # Comma-separated allowed origins; empty string = allow all (dev only)
    cors_allowed_origins: str = ""

    # --- Logging ---
    log_file: str = "inspection_log.jsonl"

    model_config = {"env_prefix": "PDF_SECRETS_", "env_file": ".env"}


settings = Settings()
