"""
backend/services/auth_service.py
Lógica central de autenticación — SQLAlchemy ORM + PostgreSQL.
"""

import hashlib
import hmac
import secrets
import logging
import time
import threading
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import jwt
from fastapi import Request

from backend.database.connection import db_session
from backend.database.models import ApiKey, Tenant, User, AuthLog

log = logging.getLogger("DistriBotAuth")

import os
_jwt_secret = os.getenv("JWT_SECRET")
if not _jwt_secret:
    raise RuntimeError("JWT_SECRET env var is required — set it before starting the server")
JWT_SECRET         = _jwt_secret
JWT_ALGO           = "HS256"
JWT_EXPIRE_MINUTES = 60 * 8  # 8 horas

_API_KEY_SALT = os.getenv("API_KEY_SALT", "")
if not _API_KEY_SALT:
    log_tmp = logging.getLogger("DistriBotAuth")
    log_tmp.warning("API_KEY_SALT no configurado — usando SHA256 sin salt (inseguro en producción)")


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _hash_key(raw_key: str) -> str:
    """HMAC-SHA256 con salt para proteger API keys contra rainbow tables.
    Si API_KEY_SALT no está configurado cae back a SHA256 plano para compatibilidad.
    En producción SIEMPRE configurar API_KEY_SALT."""
    if _API_KEY_SALT:
        return hmac.new(_API_KEY_SALT.encode(), raw_key.encode(), hashlib.sha256).hexdigest()
    return hashlib.sha256(raw_key.encode()).hexdigest()

def _get_ip(request: Optional[Request]) -> str:
    if not request:
        return ""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        # Usar el último valor: lo agrega el proxy de confianza más externo (Render)
        # El primero puede ser falsificado por el cliente
        return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else ""

def _log_audit(tipo: str, resultado: str, tenant_id: str = None,
               motivo: str = None, request: Request = None):
    try:
        with db_session() as db:
            db.add(AuthLog(
                tenant_id  = tenant_id,
                tipo       = tipo,
                resultado  = resultado,
                motivo     = motivo,
                ip         = _get_ip(request),
                user_agent = request.headers.get("user-agent", "") if request else "",
            ))
            db.commit()
    except Exception as e:
        log.error(f"Error escribiendo auth_log: {e}")


# ─── API Key ──────────────────────────────────────────────────────────────────

_INVALID_KEY = object()  # sentinel — distingue "key inválida" de "key sin sede"

def validate_api_key(raw_key: str, tenant_id: str, request: Request = None):
    """Valida la API key.
    Retorna:
      - _INVALID_KEY   → key inválida / tenant inactivo
      - None           → key válida, sin sede asignada aún
      - int            → key válida, sede_id asociada
    """
    key_hash = _hash_key(raw_key)
    with db_session() as db:
        row = (
            db.query(ApiKey, Tenant.activo.label("tenant_activo"))
            .join(Tenant, Tenant.id == ApiKey.tenant_id)
            .filter(ApiKey.key_hash == key_hash, ApiKey.tenant_id == tenant_id)
            .first()
        )

        if not row:
            _log_audit("api_key", "fail", tenant_id, "key_invalida", request)
            return _INVALID_KEY

        api_key, tenant_activo = row
        if not api_key.activa:
            _log_audit("api_key", "fail", tenant_id, "key_inactiva", request)
            return _INVALID_KEY
        if not tenant_activo:
            _log_audit("api_key", "fail", tenant_id, "tenant_inactivo", request)
            return _INVALID_KEY

        api_key.last_used = datetime.now(timezone.utc)
        db.commit()
        _log_audit("api_key", "ok", tenant_id, request=request)
        return api_key.sede_id  # int o None si no tiene sede asignada


# ─── Login ────────────────────────────────────────────────────────────────────

def login_user(username: str, password: str, tenant_id: str,
               request: Request = None) -> dict:
    """Retorna {"ok": True, "token": str} o {"ok": False, "reason": str}."""
    with db_session() as db:
        row = (
            db.query(User, Tenant.activo.label("tenant_activo"))
            .join(Tenant, Tenant.id == User.tenant_id)
            .filter(User.username == username, User.tenant_id == tenant_id)
            .first()
        )

        if not row:
            _log_audit("login", "fail", tenant_id, "user_no_existe", request)
            return {"ok": False, "reason": "user_no_existe"}

        user, tenant_activo = row
        if not user.activo:
            _log_audit("login", "fail", tenant_id, "user_inactivo", request)
            return {"ok": False, "reason": "user_inactivo"}
        if not tenant_activo:
            _log_audit("login", "fail", tenant_id, "tenant_inactivo", request)
            return {"ok": False, "reason": "tenant_inactivo"}
        if not bcrypt.checkpw(password.encode(), user.password_hash.encode()):
            _log_audit("login", "fail", tenant_id, "pass_incorrecta", request)
            return {"ok": False, "reason": "pass_incorrecta"}

        user.last_login = datetime.now(timezone.utc)
        db.commit()

        token = _create_jwt(tenant_id, username, user.id)
        _log_audit("login", "ok", tenant_id, request=request)
        log.info(f"[Auth] Login OK: user_id={user.id} tenant={tenant_id}")
        return {"ok": True, "token": token, "rol": user.rol}


def find_user_tenants(username: str, password: str,
                      request: Request = None) -> dict:
    """
    Busca el username en todos los tenants activos y verifica la contraseña.

    Retorna uno de estos dicts:
      {"status": "ok",           "token": ..., "tenant_id": ..., "username": ...}
      {"status": "multi_tenant", "tenants": [{"id": ..., "nombre": ...}]}
      {"status": "fail"}
    """
    with db_session() as db:
        # Buscar en TODOS los tenants (activos e inactivos) para poder distinguir el motivo
        rows = (
            db.query(User, Tenant)
            .join(Tenant, Tenant.id == User.tenant_id)
            .filter(User.username == username)
            .all()
        )

        # Filtrar los que tienen contraseña correcta
        matches = [
            (user, tenant) for user, tenant in rows
            if bcrypt.checkpw(password.encode(), user.password_hash.encode())
        ]

        if not matches:
            _log_audit("login", "fail", None, "credenciales_invalidas", request)
            return {"status": "fail"}

        # Si la contraseña es correcta pero el tenant está inactivo → mensaje específico
        tenant_inactivos = [(u, t) for u, t in matches if not t.activo]
        active_matches   = [(u, t) for u, t in matches if t.activo]

        if not active_matches and tenant_inactivos:
            _log_audit("login", "fail", tenant_inactivos[0][1].id, "tenant_inactivo", request)
            return {"status": "tenant_inactivo"}

        # De los que tienen tenant activo, filtrar solo users activos
        active = [(user, tenant) for user, tenant in active_matches if user.activo]

        if not active:
            _log_audit("login", "fail", None, "user_inactivo", request)
            return {"status": "user_inactivo"}

        if len(active) == 1:
            user, tenant = active[0]
            user.last_login = datetime.now(timezone.utc)
            db.commit()
            token = _create_jwt(tenant.id, username, user.id)
            _log_audit("login", "ok", tenant.id, request=request)
            log.info(f"[Auth] Login OK (auto-tenant): user_id={user.id} tenant={tenant.id}")
            return {"status": "ok", "token": token,
                    "tenant_id": tenant.id, "username": username,
                    "tenant_nombre": tenant.nombre, "rol": user.rol}

        # Múltiples empresas con el mismo usuario/contraseña
        tenants = [{"id": t.id, "nombre": t.nombre} for _, t in active]
        log.info(f"[Auth] Multi-tenant para '{username}': {[t['id'] for t in tenants]}")
        return {"status": "multi_tenant", "tenants": tenants}


# ─── JWT ──────────────────────────────────────────────────────────────────────

def _create_jwt(tenant_id: str, username: str, user_id: int) -> str:
    with db_session() as db:
        row = (
            db.query(User.rol, Tenant.plan)
            .join(Tenant, Tenant.id == User.tenant_id)
            .filter(User.id == user_id, User.tenant_id == tenant_id)
            .first()
        )
    rol  = (row.rol  if row else None) or "operador"
    plan = (row.plan if row else None) or "starter"
    now = datetime.now(timezone.utc)
    payload = {
        "tenant_id": tenant_id,
        "username":  username,
        "user_id":   user_id,
        "plan":      plan,
        "rol":       rol,
        "exp":       now + timedelta(minutes=JWT_EXPIRE_MINUTES),
        "iat":       now,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGO)


def refresh_jwt(tenant_id: str, username: str, user_id: int) -> str:
    """Emite un nuevo JWT con las mismas claims y expiry renovado."""
    return _create_jwt(tenant_id, username, user_id)


def verify_jwt(token: str, request: Request = None) -> Optional[dict]:
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGO])
    except jwt.ExpiredSignatureError:
        _log_audit("jwt", "fail", motivo="token_expirado", request=request)
        return None
    except jwt.InvalidTokenError:
        _log_audit("jwt", "fail", motivo="token_invalido", request=request)
        return None


# ─── Gestión de usuarios ──────────────────────────────────────────────────────

def is_username_taken(username: str) -> bool:
    """Devuelve True si el username ya existe en CUALQUIER tenant activo."""
    with db_session() as db:
        return db.query(User).filter(
            User.username == username,
            User.activo,
        ).first() is not None


# ─── Generar API key ──────────────────────────────────────────────────────────

def generate_api_key(tenant_id: str, descripcion: str = "") -> str:
    raw_key  = f"dbk_{secrets.token_urlsafe(32)}"
    key_hash = _hash_key(raw_key)
    with db_session() as db:
        db.add(ApiKey(
            tenant_id   = tenant_id,
            key_hash    = key_hash,
            descripcion = descripcion,
        ))
        db.commit()
    return raw_key


# ─── Perfil de usuario ────────────────────────────────────────────────────────

def get_tenant_nombre(tenant_id: str) -> str:
    with db_session() as db:
        t = db.query(Tenant).filter(Tenant.id == tenant_id).first()
        return t.nombre if t else tenant_id


def get_user_info(user_id: int, tenant_id: str) -> Optional[dict]:
    with db_session() as db:
        row = (
            db.query(User, Tenant)
            .join(Tenant, Tenant.id == User.tenant_id)
            .filter(User.id == user_id, User.tenant_id == tenant_id)
            .first()
        )
        if not row:
            return None
        user, tenant = row
        return {
            "user_id":       user.id,
            "username":      user.username,
            "nombre":        user.nombre,
            "tenant_id":     tenant.id,
            "tenant_nombre": tenant.nombre,
            "last_login":    user.last_login.isoformat() if user.last_login else None,
        }


def change_password(user_id: int, tenant_id: str,
                    current_password: str, new_password: str) -> dict:
    with db_session() as db:
        user = (
            db.query(User)
            .filter(User.id == user_id, User.tenant_id == tenant_id)
            .first()
        )
        if not user:
            return {"ok": False, "error": "Usuario no encontrado"}
        if not bcrypt.checkpw(current_password.encode(), user.password_hash.encode()):
            return {"ok": False, "error": "Contraseña actual incorrecta"}
        if len(new_password) < 8:
            return {"ok": False, "error": "Mínimo 8 caracteres"}
        user.password_hash = bcrypt.hashpw(new_password.encode(), bcrypt.gensalt()).decode()
        db.commit()
        log.info(f"[Auth] Password changed: user_id={user_id}")
        return {"ok": True}


_tenant_cache: dict[str, tuple[bool, float]] = {}  # {tenant_id: (activo, monotonic_ts)}
_tenant_cache_lock = threading.Lock()
_TENANT_CACHE_TTL = 300  # 5 minutos


def check_tenant_active(tenant_id: str) -> bool:
    """Verifica si el tenant sigue activo con cache de 5 min para evitar 1 query por request."""
    now = time.monotonic()
    with _tenant_cache_lock:
        cached = _tenant_cache.get(tenant_id)
        if cached and now - cached[1] < _TENANT_CACHE_TTL:
            return cached[0]
    with db_session() as db:
        activo = db.query(Tenant.activo).filter(Tenant.id == tenant_id).scalar()
        result = activo is True  # NULL y False se tratan como inactivo
    with _tenant_cache_lock:
        _tenant_cache[tenant_id] = (result, now)
    return result


def invalidate_tenant_cache(tenant_id: str) -> None:
    """Invalida el cache de un tenant — llamar al desactivarlo desde admin."""
    with _tenant_cache_lock:
        _tenant_cache.pop(tenant_id, None)
