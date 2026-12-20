"""Application configuration using environment variables with safe local defaults."""

from __future__ import annotations

import secrets
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = PROJECT_ROOT / "backend" / "data"
UPLOADS_DIR = DATA_DIR / "uploads"
REPORTS_DIR = DATA_DIR / "reports"
MODELS_DIR = DATA_DIR / "models"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_ENV: str = "development"
    APP_NAME: str = "PREVENTIQ AI"
    API_VERSION: str = "v1"

    SECRET_KEY: str = ""
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    MAX_UPLOAD_SIZE_MB: int = 20

    DATABASE_URL: str = f"sqlite:///{(DATA_DIR / 'preventiq.db').as_posix()}"

    # Optional Supabase
    SUPABASE_URL: str = ""
    SUPABASE_PUBLISHABLE_KEY: str = ""
    SUPABASE_SECRET_KEY: str = ""

    # Optional LLM APIs (backend only!)
    LLM_PROVIDER: str = "auto"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.0-flash"
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-120b"

    def ensure_runtime_dirs(self) -> None:
        for d in (DATA_DIR, UPLOADS_DIR, REPORTS_DIR, MODELS_DIR):
            d.mkdir(parents=True, exist_ok=True)

    @property
    def jwt_secret(self) -> str:
        if self.SECRET_KEY and self.SECRET_KEY != "change-this-to-a-long-random-secret-in-production":
            return self.SECRET_KEY
        # Stable dev key persisted locally so restarts keep sessions valid without hardcoding secrets
        key_file = DATA_DIR / ".local_jwt_secret"
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if key_file.exists():
            return key_file.read_text(encoding="utf-8").strip()
        generated = secrets.token_urlsafe(48)
        key_file.write_text(generated, encoding="utf-8")
        return generated

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024


settings = Settings()
settings.ensure_runtime_dirs()
