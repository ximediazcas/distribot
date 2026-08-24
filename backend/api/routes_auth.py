"""
backend/api/routes_auth.py
Endpoints de autenticación + dependencias FastAPI reutilizables.
"""

import threading
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Header, HTTPException, Depends, Request, status, Response
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from typing import Optional
import os

from backend.services.auth_service import (
    validate_api_key, _INVALID_KEY, login_user, verify_jwt, find_user_tenants,
    get_tenant_nombre, get_user_info, refresh_jwt, check_tenant_active,
    change_password as svc_change_password,
)

# ─── Rate limiting en login ─────────────────────────────────────────────────────
# Por IP: 5 intentos / minuto
# Por username: 5 intentos / minuto + bloqueo temporal tras 5 fallos consecutivos
_login_attempts_by_ip: dict[str, deque] = defaultdict(deque)
_login_failures_by_user: dict[str, deque] = defaultdict(deque)  # para bloqueo temporal
_rl_lock = threading.Lock()

def _check_login_rate(ip: str, username: str) -> tuple[bool, str]:
    """Valida rate limiting por IP y username.
    Retorna (permitido: bool, motivo: str).
    """
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=60)

    with _rl_lock:
        # Límite por IP: 5 intentos / minuto
        dq_ip = _login_attempts_by_ip[ip]
        while dq_ip and dq_ip[0] < cutoff:
            dq_ip.popleft()
        if len(dq_ip) >= 5:
            return False, "IP bloqueada (demasiados intentos)"
        dq_ip.append(now)

        # Límite por username: 5 intentos / minuto
        dq_user = _login_failures_by_user[username]
        while dq_user and dq_user[0] < cutoff:
            dq_user.popleft()
        if len(dq_user) >= 5:
            return False, "Cuenta bloqueada temporalmente (demasiados intentos fallidos)"

    return True, ""

def _record_login_failure(username: str):
    """Registra un intento fallido para el username."""
    now = datetime.now(timezone.utc)
    with _rl_lock:
        _login_failures_by_user[username].append(now)

router = APIRouter(prefix="/auth", tags=["auth"])
bearer = HTTPBearer(auto_error=False)

_COOKIE_NAME = "distribot_auth"

def _set_auth_cookie(response: Response, token: str):
    """Configura la cookie httpOnly, Secure, SameSite con el JWT."""
    is_prod = os.getenv("ENVIRONMENT", "development") == "production"
    response.set_cookie(
        key=_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=is_prod,  # Solo HTTPS en producción
        samesite="lax",
        max_age=8 * 3600,  # 8 horas (mismo que el JWT)
        path="/",
    )

def _clear_auth_cookie(response: Response):
    """Borra la cookie de autenticación."""
    response.delete_cookie(
        key=_COOKIE_NAME,
        path="/",
        secure=os.getenv("ENVIRONMENT") == "production",
    )

_MSG_INACTIVE = "Tu cuenta está desactivada. Contacta con tu proveedor de servicio."


# ─── Modelos ──────────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    username:  str
    password:  str
    tenant_id: Optional[str] = None  # Opcional: si no se envía, se busca en todos los tenants

class LoginResponse(BaseModel):
    access_token: str
    token_type:   str = "bearer"
    tenant_id:    str
    username:     str


# ─── Endpoints ────────────────────────────────────────────────────────────────

@router.post("/login")
async def login(body: LoginRequest, request: Request):
    ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()
    permitido, motivo = _check_login_rate(ip, body.username)
    if not permitido:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=motivo,
        )

    # Caso 1: tenant_id conocido → login directo
    if body.tenant_id:
        result = login_user(body.username, body.password, body.tenant_id, request)
        if not result["ok"]:
            _record_login_failure(body.username)
            reason = result["reason"]
            if reason == "user_inactivo":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=_MSG_INACTIVE,
                )
            if reason == "tenant_inactivo":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="El acceso a esta empresa está suspendido.",
                )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Credenciales incorrectas",
            )

        response = JSONResponse(
            status_code=200,
            content={
                "tenant_id":     body.tenant_id,
                "username":      body.username,
                "tenant_nombre": get_tenant_nombre(body.tenant_id),
                "rol":           result.get("rol", "operador"),
            },
        )
        _set_auth_cookie(response, result["token"])
        return response

    # Caso 2: sin tenant_id → buscar en todos los tenants
    result = find_user_tenants(body.username, body.password, request)

    if result["status"] == "fail":
        _record_login_failure(body.username)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciales incorrectas",
        )

    if result["status"] == "user_inactivo":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=_MSG_INACTIVE,
        )

    if result["status"] == "tenant_inactivo":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="El acceso a esta empresa está suspendido. Contacta con soporte.",
        )

    if result["status"] == "multi_tenant":
        return {"requires_tenant": True, "tenants": result["tenants"]}

    # status == "ok" → login automático
    response = JSONResponse(
        status_code=200,
        content={
            "tenant_id":     result["tenant_id"],
            "username":      result["username"],
            "tenant_nombre": result.get("tenant_nombre", result["tenant_id"]),
            "rol":           result.get("rol", "operador"),
        },
    )
    _set_auth_cookie(response, result["token"])
    return response


# ─── Dependencias reutilizables ───────────────────────────────────────────────

def require_api_key(
    request:     Request,
    x_tenant_id: str = Header(...),
    x_api_key:   str = Header(...),
) -> dict:
    """Para endpoints del agente — valida x-api-key + x-tenant-id.
    Retorna {"tenant_id": str, "sede_id": int|None}."""
    result = validate_api_key(x_api_key, x_tenant_id, request)
    if result is _INVALID_KEY:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="API key inválida o tenant no autorizado",
        )
    return {"tenant_id": x_tenant_id, "sede_id": result}  # result = int o None


def require_jwt(
    request:     Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer),
    x_tenant_id: Optional[str] = Header(default=None),
) -> dict:
    """Para endpoints del chatbot web — valida JWT desde cookie httpOnly O Bearer header."""
    token = None

    # Intenta leer desde cookie httpOnly (SEC-04 fix)
    if _COOKIE_NAME in request.cookies:
        token = request.cookies[_COOKIE_NAME]
    # Fallback a Bearer token header para compatibilidad temporal
    elif credentials:
        token = credentials.credentials

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token requerido",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = verify_jwt(token, request)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido o expirado",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if x_tenant_id and payload["tenant_id"] != x_tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant no coincide con el token",
        )
    # Verificar en tiempo real que el tenant sigue activo (bloquea sesiones al desactivar)
    if not check_tenant_active(payload["tenant_id"]):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cuenta suspendida. Contacta con soporte.",
        )
    return payload


# ─── Perfil ───────────────────────────────────────────────────────────────────

@router.get("/me")
async def get_me(payload: dict = Depends(require_jwt)):
    info = get_user_info(payload["user_id"], payload["tenant_id"])
    if not info:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    return info


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password:     str
    confirm_password: str


@router.post("/change-password")
async def change_password_endpoint(
    body: ChangePasswordRequest,
    payload: dict = Depends(require_jwt),
):
    if body.new_password != body.confirm_password:
        raise HTTPException(status_code=400, detail="Las contraseñas no coinciden")
    result = svc_change_password(
        payload["user_id"], payload["tenant_id"],
        body.current_password, body.new_password,
    )
    if not result["ok"]:
        raise HTTPException(status_code=400, detail=result["error"])
    return {"ok": True}


@router.post("/refresh")
async def refresh_token(payload: dict = Depends(require_jwt)):
    """Renueva el JWT sin re-autenticar. El token actual debe ser válido (no expirado)."""
    new_token = refresh_jwt(payload["tenant_id"], payload["username"], payload["user_id"])
    response = JSONResponse({"success": True})
    _set_auth_cookie(response, new_token)
    return response


@router.post("/logout")
async def logout_endpoint():
    """Limpia la cookie de autenticación."""
    response = JSONResponse({"success": True})
    _clear_auth_cookie(response)
    return response


def get_tenant_flexible(
    request:     Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer),
    x_tenant_id: Optional[str] = Header(default=None),
    x_api_key:   Optional[str] = Header(default=None),
) -> str:
    """Acepta JWT desde cookie httpOnly O Bearer header (chatbot) O API key (agente). Para endpoints compartidos."""
    # Intenta desde cookie
    if _COOKIE_NAME in request.cookies:
        payload = verify_jwt(request.cookies[_COOKIE_NAME], request)
        if payload:
            return payload["tenant_id"]
    # Fallback a Bearer token
    if credentials:
        payload = verify_jwt(credentials.credentials, request)
        if payload:
            return payload["tenant_id"]
    # Fallback a API key
    if x_api_key and x_tenant_id:
        if validate_api_key(x_api_key, x_tenant_id, request) is not _INVALID_KEY:
            return x_tenant_id
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Autenticación requerida",
    )


def require_tenant_admin(payload: dict = Depends(require_jwt)) -> dict:
    """Dependency: requiere que el usuario tenant tenga rol='admin'."""
    if payload.get("rol") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Se requiere rol admin para esta acción",
        )
    return payload