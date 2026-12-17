from __future__ import annotations

import os
from pathlib import Path
from typing import List


def _load_dotenv_if_present() -> None:
    """Load key=value pairs from backend/.env if present without overriding env."""
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv_if_present()


def _default_database_url() -> str:
    if os.getenv("VERCEL"):
        return "sqlite:////tmp/edu_pulse.db"
    return "sqlite:///./edu_pulse.db"


def _normalize_database_url(url: str) -> str:
    if url.startswith("postgres://"):
        return "postgresql+psycopg2://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg2://" + url[len("postgresql://") :]
    return url


class Settings:
    """Application settings sourced from environment variables."""

    APP_NAME: str = "AI-Powered Instant Learning & Continuous Assessment System"
    APP_VERSION: str = "1.0.0"
    DATABASE_URL: str = _normalize_database_url(
        os.getenv("DATABASE_URL") or _default_database_url()
    )
    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "auto").lower()
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "").strip()
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
    JWT_SECRET: str = os.getenv("JWT_SECRET", "batch18-dev-secret-key-change-me")
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "720"))
    MAX_UPLOAD_MB: int = int(os.getenv("MAX_UPLOAD_MB", "15"))
    WEAK_CONCEPT_THRESHOLD: float = float(os.getenv("WEAK_CONCEPT_THRESHOLD", "65.0"))

    @property
    def cors_origins(self) -> List[str]:
        raw = os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000",
        )
        return [origin.strip() for origin in raw.split(",") if origin.strip()]


settings = Settings()
