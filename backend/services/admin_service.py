"""
backend/services/admin_service.py
Lógica del panel de administración — gestión de tenants, usuarios y API keys.
"""

import bcrypt
import logging
from datetime import datetime, timedelta, timezone
from sqlalchemy import func

from backend.database.connection import db_session
from backend.database.models import Tenant, User, ApiKey, Stock, Entrada, Salida, Sede, Proveedor, TenantSubscription
from backend.services.auth_service import generate_api_key, is_username_taken, invalidate_tenant_cache

log = logging.getLogger("DistriBotAdmin")

# Los cuatro planes que se venden. Los límites salen del catálogo comercial
# (frontend/js/data/planes.js); si cambian allá, cambian aquí. None = ilimitado.
_VALID_PLANS      = {"starter", "comercial", "professional", "empresarial"}
_PLAN_SEDE_LIMITS = {"starter": 1, "comercial": 2, "professional": 5,  "empresarial": None}
_PLAN_USER_LIMITS = {"starter": 2, "comercial": 5, "professional": 12, "empresarial": None}

# Orden de menor a mayor, para los gatings del tipo "de este plan hacia arriba".
PLANES_ORDEN = ["starter", "comercial", "professional", "empresarial"]


def plan_al_menos(plan: str, minimo: str) -> bool:
    """True si `plan` está al nivel de `minimo` o por encima."""
    try:
        return PLANES_ORDEN.index(plan) >= PLANES_ORDEN.index(minimo)
    except ValueError:
        return False


# ─── Tenants ──────────────────────────────────────────────────────────────────

def list_tenants() -> list[dict]:
    with db_session() as db:
        user_sq = (
            db.query(User.tenant_id, func.count(User.id).label("cnt"))
            .filter(User.activo)
            .group_by(User.tenant_id)
            .subquery()
        )
        key_sq = (
            db.query(ApiKey.tenant_id, func.count(ApiKey.id).label("cnt"))
            .filter(ApiKey.activa)
            .group_by(ApiKey.tenant_id)
            .subquery()
        )
        sync_sq = (
            db.query(Stock.tenant_id, func.max(Stock.synced_at).label("last_sync"))
            .group_by(Stock.tenant_id)
            .subquery()
        )
        rows = (
            db.query(
                Tenant,
                func.coalesce(user_sq.c.cnt, 0).label("users_count"),
                func.coalesce(key_sq.c.cnt, 0).label("keys_count"),
                sync_sq.c.last_sync,
            )
            .outerjoin(user_sq, user_sq.c.tenant_id == Tenant.id)
            .outerjoin(key_sq,  key_sq.c.tenant_id  == Tenant.id)
            .outerjoin(sync_sq, sync_sq.c.tenant_id == Tenant.id)
            .order_by(Tenant.created_at)
            .all()
        )
        return [
            {
                "id":          t.id,
                "nombre":      t.nombre,
                "activo":      t.activo,
                "plan":        t.plan,
                "created_at":  t.created_at.isoformat() if t.created_at else None,
                "users_count": users_count,
                "keys_count":  keys_count,
                "last_sync":   last_sync.isoformat() if last_sync else None,
            }
            for t, users_count, keys_count, last_sync in rows
        ]


def get_tenant_detail(tenant_id: str) -> dict | None:
    with db_session() as db:
        t = db.query(Tenant).filter(Tenant.id == tenant_id).first()
        if not t:
            return None

        users = db.query(
            User.id, User.username, User.nombre, User.activo, User.last_login
        ).filter(User.tenant_id == tenant_id).all()

        keys = db.query(
            ApiKey.id, ApiKey.descripcion, ApiKey.activa, ApiKey.created_at, ApiKey.last_used
        ).filter(ApiKey.tenant_id == tenant_id).all()

        # 2 queries en vez de 4: max+count en Stock juntos, luego entradas+salidas en una
        stock_stats = db.query(
            func.max(Stock.synced_at), func.count(Stock.id)
        ).filter(Stock.tenant_id == tenant_id).first()

        mov_stats = db.query(
            func.max(Entrada.synced_at), func.max(Salida.synced_at)
        ).filter(Entrada.tenant_id == tenant_id).first()

        last_stock    = stock_stats[0]
        n_productos   = stock_stats[1]
        last_entradas = mov_stats[0]
        last_salidas  = mov_stats[1]

        return {
            "id":          t.id,
            "nombre":      t.nombre,
            "activo":      t.activo,
            "plan":        t.plan,
            "created_at":  t.created_at.isoformat() if t.created_at else None,
            "webhook_url": t.webhook_url,
            "alert_email": t.alert_email,
            "referencia": {
                "permite":       bool(t.permite_referencia),
                "ciudad":        t.ciudad,
                "consentida_at":  t.referencia_consentida_at.isoformat()
                                  if t.referencia_consentida_at else None,
                "consentida_por": t.referencia_consentida_por,
            },
            "sync": {
                "stock":       last_stock.isoformat()    if last_stock    else None,
                "entradas":    last_entradas.isoformat() if last_entradas else None,
                "salidas":     last_salidas.isoformat()  if last_salidas  else None,
                "n_productos": n_productos,
            },
            "users": [
                {
                    "id":         u.id,
                    "username":   u.username,
                    "nombre":     u.nombre,
                    "activo":     u.activo,
                    "last_login": u.last_login.isoformat() if u.last_login else None,
                }
                for u in users
            ],
            "api_keys": [
                {
                    "id":          k.id,
                    "descripcion": k.descripcion,
                    "activa":      k.activa,
                    "created_at":  k.created_at.isoformat() if k.created_at else None,
                    "last_used":   k.last_used.isoformat()  if k.last_used  else None,
                }
                for k in keys
            ],
        }


def create_tenant(tenant_id: str, nombre: str, plan: str = "starter") -> dict:
    if plan not in _VALID_PLANS:
        return {"ok": False, "error": f"Plan inválido. Valores permitidos: {', '.join(_VALID_PLANS)}"}
    with db_session() as db:
        if db.query(Tenant).filter(Tenant.id == tenant_id).first():
            return {"ok": False, "error": f"El tenant '{tenant_id}' ya existe."}

        # Crea tenant
        tenant = Tenant(id=tenant_id, nombre=nombre, plan=plan, activo=True)
        db.add(tenant)
        db.flush()

        # Crea sede principal
        db.add(Sede(tenant_id=tenant_id, nombre="Principal", activo=True))

        # Crea suscripción "starter" automática (trial 30 días)
        fecha_inicio = datetime.now(timezone.utc)
        fecha_renovacion = fecha_inicio + timedelta(days=30)
        subscription = TenantSubscription(
            tenant_id=tenant_id,
            plan_id="starter",
            estado="trial",
            fecha_inicio=fecha_inicio,
            fecha_renovacion=fecha_renovacion,
            ciclo="mensual",
            precio_pactado=0.0,
            notas="Trial automático al crear tenant",
        )
        db.add(subscription)

        db.commit()
        log.info(f"[Admin] Tenant creado: {tenant_id} plan={plan} + subscription starter (trial)")
        return {"ok": True}


def toggle_tenant(tenant_id: str) -> dict:
    with db_session() as db:
        t = db.query(Tenant).filter(Tenant.id == tenant_id).first()
        if not t:
            return {"ok": False, "error": "Tenant no encontrado"}
        t.activo = not t.activo
        db.commit()
        invalidate_tenant_cache(tenant_id)
        log.info(f"[Admin] Tenant {tenant_id} → activo={t.activo}")
        return {"ok": True, "activo": t.activo}


# ─── Usuarios ─────────────────────────────────────────────────────────────────

def create_user(tenant_id: str, username: str, password: str, nombre: str = "") -> dict:
    with db_session() as db:
        tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
        if not tenant:
            return {"ok": False, "error": f"Tenant '{tenant_id}' no existe."}
        user_limit = _PLAN_USER_LIMITS.get(tenant.plan, 3)
        if user_limit is not None:
            current = db.query(func.count(User.id)).filter(
                User.tenant_id == tenant_id, User.activo
            ).scalar()
            if current >= user_limit:
                return {"ok": False, "error": f"Plan {tenant.plan}: límite de {user_limit} usuarios activos alcanzado. Actualiza el plan para agregar más."}
        if is_username_taken(username):
            return {"ok": False, "error": f"El usuario '{username}' ya existe en otro tenant."}
        password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
        db.add(User(
            tenant_id     = tenant_id,
            username      = username,
            password_hash = password_hash,
            nombre        = nombre or username,
        ))
        db.commit()
        log.info(f"[Admin] Usuario creado en tenant={tenant_id}")
        return {"ok": True}


def toggle_user(user_id: int, tenant_id: str) -> dict:
    with db_session() as db:
        u = db.query(User).filter(User.id == user_id, User.tenant_id == tenant_id).first()
        if not u:
            return {"ok": False, "error": "Usuario no encontrado"}
        u.activo = not u.activo
        db.commit()
        return {"ok": True, "activo": u.activo}


def reset_user_password(user_id: int, tenant_id: str, new_password: str) -> dict:
    if len(new_password) < 8:
        return {"ok": False, "error": "Mínimo 8 caracteres"}
    with db_session() as db:
        u = db.query(User).filter(User.id == user_id, User.tenant_id == tenant_id).first()
        if not u:
            return {"ok": False, "error": "Usuario no encontrado"}
        u.password_hash = bcrypt.hashpw(new_password.encode(), bcrypt.gensalt()).decode()
        db.commit()
        log.info(f"[Admin] Password reseteado: user_id={user_id} tenant={tenant_id}")
        return {"ok": True}


# ─── API Keys ─────────────────────────────────────────────────────────────────

def create_api_key(tenant_id: str, descripcion: str = "") -> dict:
    if not descripcion:
        descripcion = "agente principal"
    raw_key = generate_api_key(tenant_id, descripcion)
    log.info(f"[Admin] API key creada para tenant={tenant_id}")
    return {"ok": True, "key": raw_key}


def deactivate_key(key_id: int, tenant_id: str) -> dict:
    with db_session() as db:
        k = db.query(ApiKey).filter(ApiKey.id == key_id, ApiKey.tenant_id == tenant_id).first()
        if not k:
            return {"ok": False, "error": "API key no encontrada"}
        k.activa = False
        db.commit()
        log.info(f"[Admin] API key #{key_id} desactivada para tenant={tenant_id}")
        return {"ok": True}


# ─── Sedes ────────────────────────────────────────────────────────────────────

def list_sedes(tenant_id: str) -> list[dict]:
    with db_session() as db:
        sedes = db.query(Sede).filter(Sede.tenant_id == tenant_id).order_by(Sede.id).all()
        return [
            {"id": s.id, "nombre": s.nombre, "direccion": s.direccion,
             "activo": s.activo, "created_at": s.created_at.isoformat() if s.created_at else None}
            for s in sedes
        ]


def create_sede(tenant_id: str, nombre: str, direccion: str = "") -> dict:
    with db_session() as db:
        tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
        if not tenant:
            return {"ok": False, "error": "Tenant no encontrado"}
        limit = _PLAN_SEDE_LIMITS.get(tenant.plan)
        if limit is not None:
            count = db.query(func.count(Sede.id)).filter(
                Sede.tenant_id == tenant_id, Sede.activo
            ).scalar()
            if count >= limit:
                return {
                    "ok": False,
                    "error": f"El plan '{tenant.plan}' permite máximo {limit} sede(s). "
                             f"Actualiza a un plan superior para agregar más.",
                }
        sede = Sede(tenant_id=tenant_id, nombre=nombre, direccion=direccion, activo=True)
        db.add(sede)
        db.commit()
        db.refresh(sede)
        log.info(f"[Admin] Sede creada: '{nombre}' para tenant={tenant_id}")
        return {"ok": True, "sede_id": sede.id, "nombre": sede.nombre}


def toggle_sede(sede_id: int, tenant_id: str) -> dict:
    with db_session() as db:
        s = db.query(Sede).filter(Sede.id == sede_id, Sede.tenant_id == tenant_id).first()
        if not s:
            return {"ok": False, "error": "Sede no encontrada"}
        s.activo = not s.activo
        db.commit()
        return {"ok": True, "activo": s.activo}


# ─── Proveedores ───────────────────────────────────────────────────────────────

def list_proveedores(tenant_id: str) -> list[dict]:
    with db_session() as db:
        provs = db.query(Proveedor).filter(Proveedor.tenant_id == tenant_id).order_by(Proveedor.nombre).all()
        return [
            {"id": p.id, "nombre": p.nombre, "numero_documento": p.numero_documento, "contacto": p.contacto,
             "telefono": p.telefono, "email": p.email, "activo": p.activo,
             "created_at": p.created_at.isoformat() if p.created_at else None}
            for p in provs
        ]


def create_proveedor(tenant_id: str, nombre: str, numero_documento: str = "",
                     contacto: str = "", telefono: str = "", email: str = "") -> dict:
    with db_session() as db:
        if not db.query(Tenant).filter(Tenant.id == tenant_id).first():
            return {"ok": False, "error": "Tenant no encontrado"}
        p = Proveedor(tenant_id=tenant_id, nombre=nombre, numero_documento=numero_documento,
                      contacto=contacto, telefono=telefono, email=email, activo=True)
        db.add(p)
        db.commit()
        db.refresh(p)
        log.info(f"[Admin] Proveedor creado: '{nombre}' para tenant={tenant_id}")
        return {"ok": True, "proveedor_id": p.id, "nombre": p.nombre}


def toggle_proveedor(proveedor_id: int, tenant_id: str) -> dict:
    with db_session() as db:
        p = db.query(Proveedor).filter(Proveedor.id == proveedor_id, Proveedor.tenant_id == tenant_id).first()
        if not p:
            return {"ok": False, "error": "Proveedor no encontrado"}
        p.activo = not p.activo
        db.commit()
        return {"ok": True, "activo": p.activo}
