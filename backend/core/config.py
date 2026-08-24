"""
backend/core/config.py
Configuración centralizada del proyecto vía variables de entorno.
Uso: from backend.core.config import settings
"""

import os
from functools import lru_cache


class Settings:
    """Configuración inmutable cargada desde variables de entorno."""

    # ── Base de datos ──────────────────────────────────────────────────────────
    @property
    def database_url(self) -> str:
        return os.getenv("DATABASE_URL", "")

    # ── Seguridad ──────────────────────────────────────────────────────────────
    @property
    def admin_secret(self) -> str:
        return os.getenv("ADMIN_SECRET", "")

    @property
    def jwt_secret(self) -> str:
        return os.getenv("JWT_SECRET", "")

    @property
    def jwt_algorithm(self) -> str:
        return "HS256"

    @property
    def jwt_expire_hours(self) -> int:
        return 8

    # ── Entorno ────────────────────────────────────────────────────────────────
    @property
    def environment(self) -> str:
        return os.getenv("ENVIRONMENT", "development")

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    @property
    def log_level(self) -> str:
        return os.getenv("LOG_LEVEL", "INFO").upper()

    @property
    def enable_docs(self) -> bool:
        return os.getenv("ENABLE_DOCS", "false").lower() == "true"

    @property
    def allowed_origins(self) -> list[str]:
        raw = os.getenv("ALLOWED_ORIGINS", "")
        return [o.strip() for o in raw.split(",") if o.strip()]

    # ── IA / LLM ───────────────────────────────────────────────────────────────
    @property
    def anthropic_api_key(self) -> str:
        return os.getenv("ANTHROPIC_API_KEY", "")

    @property
    def groq_api_key(self) -> str:
        return os.getenv("GROQ_API_KEY", "")

    # ── Cookie ─────────────────────────────────────────────────────────────────
    @property
    def cookie_name(self) -> str:
        return "distribot_auth"


@lru_cache(maxsize=1)
def _build_settings() -> Settings:
    return Settings()


settings: Settings = _build_settings()
