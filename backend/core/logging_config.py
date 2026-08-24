"""
backend/core/logging_config.py
Configura logging estructurado JSON para toda la aplicación.
"""

import logging
import logging.config
import os


class _JsonFormatter(logging.Formatter):
    """Emite cada línea de log como JSON puro — compatible con Render.com y Datadog."""

    def format(self, record: logging.LogRecord) -> str:
        import json
        from datetime import datetime, timezone

        payload: dict = {
            "time":    datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
            "level":   record.levelname,
            "logger":  record.name,
            "msg":     record.getMessage(),
        }

        # Campos de contexto extra inyectados via logger.info("...", extra={...})
        for key in ("tenant_id", "user_id", "agent", "provider", "latency_ms",
                    "tokens_in", "tokens_out", "event"):
            val = record.__dict__.get(key)
            if val is not None:
                payload[key] = val

        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)

        return json.dumps(payload, ensure_ascii=False)


def setup_logging() -> None:
    """Llama una vez al inicio de la aplicación (en lifespan de FastAPI)."""
    level_name = os.getenv("LOG_LEVEL", "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)

    root = logging.getLogger()
    # Evitar configurar dos veces si se llama múltiples veces en tests
    if root.handlers:
        return

    handler = logging.StreamHandler()
    handler.setFormatter(_JsonFormatter())
    root.setLevel(level)
    root.addHandler(handler)

    # Silenciar ruido de librerías externas
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
