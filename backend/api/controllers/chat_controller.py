import os
import threading
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, field_validator
from sqlalchemy import text
from typing import List

from backend.services import ai_service
from backend.api.routes_auth import require_jwt
from backend.database.connection import get_db
from backend.database.models import ChatLog
import logging

log = logging.getLogger("DistriBotChat")

router = APIRouter()

# ─── Configuración de límites (ajustables vía env) ────────────────────────────
_CHAT_LIMIT_PER_HOUR = int(os.getenv("CHAT_LIMIT_PER_HOUR", "50"))   # mensajes/hora/tenant
_CHAT_MONTHLY_LIMIT  = int(os.getenv("CHAT_MONTHLY_LIMIT",  "500"))  # mensajes/mes/tenant

# ─── Rate limit horario por tenant (en memoria) ───────────────────────────────
_chat_timestamps: dict[str, list] = defaultdict(list)
_chat_rl_lock = threading.Lock()


def _check_chat_rate(tenant_id: str) -> bool:
    """True = dentro del límite horario. False = excedido (429)."""
    now    = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=1)
    with _chat_rl_lock:
        stamps = [t for t in _chat_timestamps[tenant_id] if t > cutoff]
        if len(stamps) >= _CHAT_LIMIT_PER_HOUR:
            return False
        stamps.append(now)
        _chat_timestamps[tenant_id] = stamps
        return True


def _atomic_increment_monthly(tenant_id: str, mes: int, limit: int) -> bool:
    """Incrementa atómicamente el contador mensual con ON CONFLICT DO UPDATE.
    Retorna True si el mensaje está dentro del límite, False si lo excede.
    Usa upsert atómico para evitar race conditions entre requests concurrentes."""
    db = get_db()
    try:
        # Upsert atómico: inserta 1 o suma 1, pero solo si count < limit
        result = db.execute(
            text("""
                INSERT INTO chat_quotas (tenant_id, mes, count)
                VALUES (:tid, :mes, 1)
                ON CONFLICT (tenant_id, mes)
                DO UPDATE SET count = chat_quotas.count + 1
                WHERE chat_quotas.count < :limit
                RETURNING count
            """),
            {"tid": tenant_id, "mes": mes, "limit": limit},
        ).fetchone()
        db.commit()
        # Si no retorna fila → el WHERE no se cumplió → límite alcanzado
        return result is not None
    except Exception as e:
        db.rollback()
        log.error(f"[Chat] Error en control de cuota mensual: {e}")
        # En caso de error de BD, permitir el mensaje (fail-open)
        return True
    finally:
        db.close()


# ─── Modelos ──────────────────────────────────────────────────────────────────

class Message(BaseModel):
    role: str
    content: str

    @field_validator("content")
    @classmethod
    def _check_length(cls, v: str) -> str:
        if len(v) > 8000:
            raise ValueError("El mensaje no puede superar 8000 caracteres")
        return v

class ChatRequest(BaseModel):
    messages: List[Message]
    session_id: str = ""


# ─── Background: guardar log ──────────────────────────────────────────────────

def _save_chat_log(
    payload: dict, req: ChatRequest, reply: str,
    tokens_in: int, tokens_out: int,
):
    """Persiste el turno de chat en background — no bloquea la respuesta."""
    try:
        db = get_db()
        try:
            user_msg = req.messages[-1] if req.messages else None
            if user_msg and user_msg.role == "user":
                db.add(ChatLog(
                    tenant_id  = payload["tenant_id"],
                    user_id    = payload.get("user_id"),
                    username   = payload.get("username", ""),
                    session_id = req.session_id or None,
                    role       = "user",
                    content    = user_msg.content,
                    tokens_in  = tokens_in,
                    tokens_out = 0,
                ))
            db.add(ChatLog(
                tenant_id  = payload["tenant_id"],
                user_id    = payload.get("user_id"),
                username   = payload.get("username", ""),
                session_id = req.session_id or None,
                role       = "assistant",
                content    = reply,
                tokens_in  = 0,
                tokens_out = tokens_out,
            ))
            db.commit()
        finally:
            db.close()
    except Exception as e:
        log.warning(f"[Chat] Error guardando historial: {e}")


# ─── Endpoint ─────────────────────────────────────────────────────────────────

@router.post("")
@router.post("/")
def chat(
    req: ChatRequest,
    background_tasks: BackgroundTasks,
    payload: dict = Depends(require_jwt),
):
    tenant_id = payload["tenant_id"]

    # 1. Rate limit horario por tenant
    if not _check_chat_rate(tenant_id):
        raise HTTPException(
            status_code=429,
            detail=f"Límite de {_CHAT_LIMIT_PER_HOUR} mensajes por hora alcanzado. Intenta más tarde.",
        )

    # 2. Cap mensual por tenant (incremento atómico — sin race condition)
    mes_actual = int(datetime.now(timezone.utc).strftime("%Y%m"))
    if not _atomic_increment_monthly(tenant_id, mes_actual, _CHAT_MONTHLY_LIMIT):
        raise HTTPException(
            status_code=429,
            detail=f"Límite mensual de {_CHAT_MONTHLY_LIMIT} mensajes alcanzado. Contacta con soporte.",
        )

    messages = [{"role": m.role, "content": m.content} for m in req.messages]
    t0 = time.monotonic()
    reply, tokens_in, tokens_out = ai_service.chat(
        messages=messages, tenant_id=tenant_id
    )
    latency_ms = int((time.monotonic() - t0) * 1000)

    log.info(
        "chat_request",
        extra={
            "event":      "chat_request",
            "tenant_id":  tenant_id,
            "user_id":    payload.get("user_id"),
            "latency_ms": latency_ms,
            "tokens_in":  tokens_in,
            "tokens_out": tokens_out,
        },
    )

    background_tasks.add_task(
        _save_chat_log, payload, req, reply, tokens_in, tokens_out
    )
    return {"reply": reply}
