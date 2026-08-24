"""
backend/api/routes_admin.py
Panel de administración — rutas protegidas con admin JWT.

Credenciales via variables de entorno:
    ADMIN_USER     (default: "admin")
    ADMIN_PASSWORD (requerido — sin default seguro)
"""

import os
import jwt
import secrets
import logging
import threading
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Depends, Request, status, Response
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from typing import Optional

from backend.services import admin_service
from backend.database.connection import get_db_dep
from sqlalchemy.orm import Session

log    = logging.getLogger("DistriBotAdmin")
router = APIRouter(prefix="/admin", tags=["admin"])
bearer = HTTPBearer(auto_error=False)

_ADMIN_COOKIE_NAME = "distribot_admin_auth"

def _set_admin_cookie(response: Response, token: str):
    """Configura la cookie httpOnly, Secure, SameSite con el JWT admin."""
    is_prod = os.getenv("ENVIRONMENT", "development") == "production"
    response.set_cookie(
        key=_ADMIN_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=is_prod,
        samesite="lax",
        max_age=12 * 3600,  # 12 horas (mismo que el JWT admin)
        path="/",
    )

def _clear_admin_cookie(response: Response):
    """Borra la cookie de administrador."""
    response.delete_cookie(
        key=_ADMIN_COOKIE_NAME,
        path="/",
        secure=os.getenv("ENVIRONMENT") == "production",
    )

_jwt_secret = os.getenv("JWT_SECRET")
if not _jwt_secret:
    raise RuntimeError("JWT_SECRET env var is required — set it before starting the server")
JWT_SECRET         = _jwt_secret
JWT_ALGO           = "HS256"
ADMIN_USER         = os.getenv("ADMIN_USER", "admin")
ADMIN_PASSWORD     = os.getenv("ADMIN_PASSWORD", "")

# ─── Rate limiting login admin (10 intentos / IP / minuto) ───────────────────
_admin_attempts: dict[str, deque] = defaultdict(deque)
_admin_rl_lock  = threading.Lock()

def _check_admin_login_rate(ip: str) -> bool:
    """Devuelve True si está dentro del límite, False si debe bloquearse.
    Usa deque con evicción por timestamp en cada llamada — sin memory leak."""
    now    = datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=60)
    with _admin_rl_lock:
        dq = _admin_attempts[ip]
        while dq and dq[0] < cutoff:
            dq.popleft()
        if len(dq) >= 10:
            return False
        dq.append(now)
        return True


# ─── Auth admin ───────────────────────────────────────────────────────────────

def _create_admin_jwt() -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "role": "admin",
        "sub":  ADMIN_USER,
        "exp":  now + timedelta(hours=12),
        "iat":  now,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGO)


def _require_admin(
    request:     Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer),
):
    """Valida JWT admin desde cookie httpOnly O Bearer header."""
    token = None

    # Intenta leer desde cookie httpOnly (SEC-04 fix)
    if _ADMIN_COOKIE_NAME in request.cookies:
        token = request.cookies[_ADMIN_COOKIE_NAME]
    # Fallback a Bearer token header para compatibilidad temporal
    elif credentials:
        token = credentials.credentials

    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token requerido")

    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGO])
        if payload.get("role") != "admin":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No autorizado")
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expirado")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token inválido")


# ─── Login admin ──────────────────────────────────────────────────────────────

class AdminLoginRequest(BaseModel):
    username: str
    password: str


@router.post("/login")
def admin_login(body: AdminLoginRequest, request: Request):
    ip = (request.headers.get("x-forwarded-for", "") or "").split(",")[-1].strip() or (
        request.client.host if request.client else "unknown"
    )
    if not _check_admin_login_rate(ip):
        raise HTTPException(status_code=429, detail="Demasiados intentos. Espera 1 minuto.")
    if not ADMIN_PASSWORD:
        raise HTTPException(status_code=503, detail="ADMIN_PASSWORD no configurado")
    # Comparación en tiempo constante para evitar timing attacks
    user_ok = secrets.compare_digest(body.username.encode(), ADMIN_USER.encode())
    pass_ok = secrets.compare_digest(body.password.encode(), ADMIN_PASSWORD.encode())
    if not user_ok or not pass_ok:
        log.warning(f"[Admin] Login fallido desde {ip}")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Credenciales incorrectas")
    token = _create_admin_jwt()
    log.info(f"[Admin] Login exitoso: {body.username} desde {ip}")

    response = JSONResponse({"success": True})
    _set_admin_cookie(response, token)
    return response


@router.post("/logout")
def admin_logout():
    """Limpia la cookie de administrador."""
    response = JSONResponse({"success": True})
    _clear_admin_cookie(response)
    return response


# ─── Tenants ──────────────────────────────────────────────────────────────────

@router.get("/tenants", dependencies=[Depends(_require_admin)])
def get_tenants():
    return admin_service.list_tenants()


@router.get("/tenants/{tenant_id}", dependencies=[Depends(_require_admin)])
def get_tenant(tenant_id: str):
    detail = admin_service.get_tenant_detail(tenant_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Tenant no encontrado")
    return detail


class CreateTenantRequest(BaseModel):
    id:     str
    nombre: str
    plan:   str = "starter"


class TenantPatchRequest(BaseModel):
    webhook_url: str | None = None
    alert_email: str | None = None
    plan:        str | None = None
    # Opt-in de referencia pública. Activarlo exige acreditar quién lo autorizó
    # del lado del cliente: nombre, cargo y de dónde consta (correo, contrato).
    permite_referencia:        bool | None = None
    referencia_consentida_por: str  | None = None
    ciudad:                    str  | None = None


@router.post("/tenants", dependencies=[Depends(_require_admin)])
def create_tenant(body: CreateTenantRequest):
    result = admin_service.create_tenant(body.id, body.nombre, body.plan)
    if not result["ok"]:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.patch("/tenants/{tenant_id}", dependencies=[Depends(_require_admin)])
def patch_tenant(
    tenant_id: str,
    body: TenantPatchRequest,
    db: Session = Depends(get_db_dep),
):
    """Actualiza campos opcionales del tenant (ej. webhook_url)."""
    from backend.database.models import Tenant
    tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant no encontrado")
    if body.webhook_url is not None:
        if body.webhook_url and not body.webhook_url.startswith("https://"):
            raise HTTPException(status_code=422, detail="webhook_url debe comenzar con https://")
        tenant.webhook_url = body.webhook_url or None
    if body.alert_email is not None:
        tenant.alert_email = body.alert_email or None
    if body.plan is not None:
        if body.plan not in admin_service._VALID_PLANS:
            raise HTTPException(
                status_code=422,
                detail=f"Plan inválido. Valores permitidos: {', '.join(admin_service.PLANES_ORDEN)}",
            )
        tenant.plan = body.plan
    if body.ciudad is not None:
        tenant.ciudad = body.ciudad.strip() or None
    if body.permite_referencia is not None:
        _set_consentimiento_referencia(db, tenant, body)
    db.commit()
    return {"ok": True, "tenant_id": tenant_id}


def _set_consentimiento_referencia(db: Session, tenant, body: TenantPatchRequest):
    """Activa o revoca el opt-in de referencia dejando traza en `audit_log`.

    Activar exige `referencia_consentida_por`: sin eso el consentimiento no es
    demostrable y la Ley 29733 lo exige. Revocar limpia los dos campos — el
    consentimiento deja de existir y la historia queda en el audit log.
    """
    from backend.database.models import AuditLog

    quien = (body.referencia_consentida_por or "").strip()
    if body.permite_referencia and not quien:
        raise HTTPException(
            status_code=422,
            detail="Para publicar una referencia hay que indicar quién la autorizó "
                   "en referencia_consentida_por (nombre, cargo y dónde consta).",
        )

    antes = {
        "permite_referencia":        tenant.permite_referencia,
        "referencia_consentida_at":  tenant.referencia_consentida_at.isoformat()
                                     if tenant.referencia_consentida_at else None,
        "referencia_consentida_por": tenant.referencia_consentida_por,
    }

    if body.permite_referencia:
        tenant.permite_referencia        = True
        tenant.referencia_consentida_at  = datetime.now(timezone.utc).replace(tzinfo=None)
        tenant.referencia_consentida_por = quien
    else:
        tenant.permite_referencia        = False
        tenant.referencia_consentida_at  = None
        tenant.referencia_consentida_por = None

    db.add(AuditLog(
        tenant_id=tenant.id,
        usuario_id=None,                       # el panel admin no autentica un usuario del tenant
        accion="autorizar" if body.permite_referencia else "revocar",
        tabla="tenants",
        registro_id=None,                      # tenants.id es str; el tenant va en tenant_id
        datos_anteriores=antes,
        datos_nuevos={
            "permite_referencia":        tenant.permite_referencia,
            "referencia_consentida_at":  tenant.referencia_consentida_at.isoformat()
                                         if tenant.referencia_consentida_at else None,
            "referencia_consentida_por": tenant.referencia_consentida_por,
            "campo":                     "permite_referencia",
        },
        fuente="crud",
    ))


@router.patch("/tenants/{tenant_id}/toggle", dependencies=[Depends(_require_admin)])
def toggle_tenant(tenant_id: str):
    result = admin_service.toggle_tenant(tenant_id)
    if not result["ok"]:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


# ─── Usuarios ─────────────────────────────────────────────────────────────────

class CreateUserRequest(BaseModel):
    username: str
    password: str
    nombre:   str = ""


@router.post("/tenants/{tenant_id}/users", dependencies=[Depends(_require_admin)])
def create_user(tenant_id: str, body: CreateUserRequest):
    result = admin_service.create_user(tenant_id, body.username, body.password, body.nombre)
    if not result["ok"]:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.patch("/tenants/{tenant_id}/users/{user_id}/toggle", dependencies=[Depends(_require_admin)])
def toggle_user(tenant_id: str, user_id: int):
    result = admin_service.toggle_user(user_id, tenant_id)
    if not result["ok"]:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


class ResetPasswordRequest(BaseModel):
    new_password: str


@router.patch("/tenants/{tenant_id}/users/{user_id}/reset-password", dependencies=[Depends(_require_admin)])
def reset_password(tenant_id: str, user_id: int, body: ResetPasswordRequest):
    result = admin_service.reset_user_password(user_id, tenant_id, body.new_password)
    if not result["ok"]:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


# ─── API Keys ─────────────────────────────────────────────────────────────────

class CreateKeyRequest(BaseModel):
    descripcion: str = ""


@router.post("/tenants/{tenant_id}/keys", dependencies=[Depends(_require_admin)])
def create_key(tenant_id: str, body: CreateKeyRequest):
    return admin_service.create_api_key(tenant_id, body.descripcion)


@router.patch("/tenants/{tenant_id}/keys/{key_id}/deactivate", dependencies=[Depends(_require_admin)])
def deactivate_key(tenant_id: str, key_id: int):
    result = admin_service.deactivate_key(key_id, tenant_id)
    if not result["ok"]:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


# ─── Sedes ────────────────────────────────────────────────────────────────────

class CreateSedeRequest(BaseModel):
    nombre:    str
    direccion: str = ""


@router.get("/tenants/{tenant_id}/sedes", dependencies=[Depends(_require_admin)])
def get_sedes(tenant_id: str):
    return admin_service.list_sedes(tenant_id)


@router.post("/tenants/{tenant_id}/sedes", dependencies=[Depends(_require_admin)])
def create_sede(tenant_id: str, body: CreateSedeRequest):
    result = admin_service.create_sede(tenant_id, body.nombre, body.direccion)
    if not result["ok"]:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.patch("/tenants/{tenant_id}/sedes/{sede_id}/toggle", dependencies=[Depends(_require_admin)])
def toggle_sede(tenant_id: str, sede_id: int):
    result = admin_service.toggle_sede(sede_id, tenant_id)
    if not result["ok"]:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


# ─── Proveedores ──────────────────────────────────────────────────────────────

class CreateProveedorRequest(BaseModel):
    nombre:            str
    numero_documento:  str = ""
    contacto:          str = ""
    telefono:          str = ""
    email:             str = ""


@router.get("/tenants/{tenant_id}/proveedores", dependencies=[Depends(_require_admin)])
def get_proveedores(tenant_id: str):
    return admin_service.list_proveedores(tenant_id)


@router.post("/tenants/{tenant_id}/proveedores", dependencies=[Depends(_require_admin)])
def create_proveedor(tenant_id: str, body: CreateProveedorRequest):
    result = admin_service.create_proveedor(
        tenant_id, body.nombre, body.numero_documento, body.contacto, body.telefono, body.email
    )
    if not result["ok"]:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.patch("/tenants/{tenant_id}/proveedores/{proveedor_id}/toggle", dependencies=[Depends(_require_admin)])
def toggle_proveedor(tenant_id: str, proveedor_id: int):
    result = admin_service.toggle_proveedor(proveedor_id, tenant_id)
    if not result["ok"]:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


# ─── Heartbeat status (lee del cache en memoria de routes_sync) ───────────────

@router.get("/tenants/{tenant_id}/agent-status", dependencies=[Depends(_require_admin)])
def get_agent_status(tenant_id: str):
    from backend.shared import heartbeat_cache
    hb = heartbeat_cache.get(tenant_id)
    if not hb:
        return {"agent_online": False, "last_heartbeat": None, "last_heartbeat_ago": None,
                "agent_version": None, "agent_hostname": None, "agent_last_error": None}
    ts = hb["ts"]
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    secs   = (datetime.now(timezone.utc) - ts).total_seconds()
    online = secs < 900
    mins   = int(secs // 60)
    ago    = "justo ahora" if mins < 1 else f"{mins}m" if mins < 60 else f"{mins // 60}h"
    return {
        "agent_online":       online,
        "last_heartbeat":     hb["ts"].isoformat(),
        "last_heartbeat_ago": ago,
        "agent_version":      hb.get("version"),
        "agent_hostname":     hb.get("hostname"),
        "agent_last_error":   hb.get("last_error"),
    }


# ─── Costos IA por tenant ─────────────────────────────────────────────────────

@router.get("/tenants/{tenant_id}/costos-ia", dependencies=[Depends(_require_admin)])
def get_costos_ia(tenant_id: str, db: Session = Depends(get_db_dep)):
    """
    Agrega tokens_in / tokens_out de chat_logs para el tenant.
    Retorna totales globales + desglose mensual (últimos 6 meses).
    """
    from backend.database.models import ChatLog
    from sqlalchemy import func

    base = db.query(ChatLog).filter(ChatLog.tenant_id == tenant_id, ChatLog.role == "assistant")

    total = base.with_entities(
        func.count(ChatLog.id).label("messages"),
        func.coalesce(func.sum(ChatLog.tokens_in),  0).label("tokens_in"),
        func.coalesce(func.sum(ChatLog.tokens_out), 0).label("tokens_out"),
    ).first()

    # Desglose por mes (últimos 6 meses)
    monthly = (
        base.with_entities(
            func.to_char(ChatLog.created_at, "YYYY-MM").label("mes"),
            func.count(ChatLog.id).label("messages"),
            func.coalesce(func.sum(ChatLog.tokens_in),  0).label("tokens_in"),
            func.coalesce(func.sum(ChatLog.tokens_out), 0).label("tokens_out"),
        )
        .group_by(func.to_char(ChatLog.created_at, "YYYY-MM"))
        .order_by(func.to_char(ChatLog.created_at, "YYYY-MM").desc())
        .limit(6)
        .all()
    )

    return {
        "tenant_id":    tenant_id,
        "total_messages":   int(total.messages),
        "tokens_in_total":  int(total.tokens_in),
        "tokens_out_total": int(total.tokens_out),
        "by_month": [
            {"mes": r.mes, "messages": int(r.messages),
             "tokens_in": int(r.tokens_in), "tokens_out": int(r.tokens_out)}
            for r in monthly
        ],
    }


# ─── Disparo manual de alertas de stock para todos los tenants ────────────────

@router.post("/alerts/check-all", dependencies=[Depends(_require_admin)])
def check_all_alerts(db: Session = Depends(get_db_dep)):
    """
    Revisa el stock de todos los tenants activos y dispara webhooks de alerta
    para quienes tengan `webhook_url` configurado y stock bajo el mínimo.
    Diseñado para ser llamado desde un cron job (ej: Render cron diario).
    """
    from backend.database.models import Tenant
    from backend.services.alert_service import check_and_fire

    tenants = db.query(Tenant).filter(
        Tenant.activo, Tenant.webhook_url is not None
    ).all()

    fired, skipped = [], []
    for t in tenants:
        try:
            check_and_fire(t.id)
            fired.append(t.id)
        except Exception as e:
            skipped.append({"tenant_id": t.id, "error": str(e)})
            log.error(f"[Admin] alert check falló para {t.id}: {e}")

    return {
        "checked": len(tenants),
        "fired":   fired,
        "skipped": skipped,
    }


# ─── Limpieza periódica de logs ───────────────────────────────────────────────

@router.post("/cleanup", dependencies=[Depends(_require_admin)])
def cleanup_logs(
    auth_logs_days: int = int(os.getenv("CLEANUP_AUTH_LOGS_DAYS", "365")),
    db: Session = Depends(get_db_dep),
):
    """
    Elimina registros antiguos para controlar el crecimiento de la BD.

    Retención por defecto (configurable vía env vars):
      - auth_logs: CLEANUP_AUTH_LOGS_DAYS (default: 365 días — Política de Privacidad §5)

    Llamar periódicamente (ej: Render cron mensual):
        POST /admin/cleanup
        Authorization: Bearer <admin_token>
    """
    from backend.database.models import AuthLog

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    auth_cutoff = now - timedelta(days=auth_logs_days)

    try:
        deleted_auth = (
            db.query(AuthLog)
            .filter(AuthLog.timestamp < auth_cutoff)
            .delete(synchronize_session=False)
        )
        db.commit()
        log.info(
            f"[Admin] Cleanup — auth_logs eliminados: {deleted_auth} "
            f"(corte: {auth_cutoff.date()})"
        )
        return {
            "ok": True,
            "auth_logs_deleted": deleted_auth,
            "auth_logs_cutoff":  auth_cutoff.date().isoformat(),
        }
    except Exception as e:
        db.rollback()
        log.error(f"[Admin] Cleanup falló: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ─── Check agentes offline + webhook opcional ──────────────────────────────────

@router.get("/agents/offline")
def check_agents_offline(
    threshold_hours: float = 1.0,
    _: None = Depends(_require_admin),
    db: Session = Depends(get_db_dep),
):
    """
    Retorna los tenants cuyo agente no ha enviado heartbeat en los últimos
    `threshold_hours` horas.

    También dispara un webhook HTTP POST si la variable de entorno
    OFFLINE_WEBHOOK_URL está configurada.

    Diseñado para ser llamado por un cron job (ej: Render cron cada 30 min):
        GET /admin/agents/offline?threshold_hours=1
        Authorization: Bearer <admin_token>
    """
    from backend.shared import heartbeat_cache
    import httpx
    from backend.database.models import Tenant

    threshold_secs = threshold_hours * 3600
    now = datetime.now(timezone.utc)

    # Obtener todos los tenants activos
    tenants = db.query(Tenant).filter(Tenant.activo).all()
    tenant_map = {t.id: t.nombre for t in tenants}

    offline = []
    for tid, nombre in tenant_map.items():
        hb = heartbeat_cache.get(tid)
        if not hb:
            # Nunca conectó
            offline.append({
                "tenant_id":     tid,
                "tenant_nombre": nombre,
                "status":        "never_connected",
                "last_heartbeat": None,
                "offline_hours":  None,
            })
        else:
            ts = hb["ts"]
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            secs = (now - ts).total_seconds()
            if secs > threshold_secs:
                offline.append({
                    "tenant_id":      tid,
                    "tenant_nombre":  nombre,
                    "status":         "offline",
                    "last_heartbeat": ts.isoformat(),
                    "offline_hours":  round(secs / 3600, 1),
                    "agent_hostname": hb.get("hostname"),
                    "last_error":     hb.get("last_error"),
                })

    # Disparar webhook si está configurado y hay agentes offline
    webhook_url = os.getenv("OFFLINE_WEBHOOK_URL", "")
    webhook_sent = False
    if webhook_url and offline:
        try:
            payload = {
                "event":          "agents_offline",
                "checked_at":     now.isoformat(),
                "threshold_hours": threshold_hours,
                "offline_count":  len(offline),
                "offline_agents": offline,
            }
            resp = httpx.post(webhook_url, json=payload, timeout=10)
            webhook_sent = resp.status_code < 300
            log.info(f"[Admin] Webhook offline enviado → HTTP {resp.status_code}")
        except Exception as e:
            log.warning(f"[Admin] Webhook offline falló: {e}")

    return {
        "checked_at":      now.isoformat(),
        "threshold_hours": threshold_hours,
        "total_tenants":   len(tenant_map),
        "offline_count":   len(offline),
        "webhook_sent":    webhook_sent,
        "offline_agents":  offline,
    }
