import os
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.core.responses import ok
from backend.database.connection import get_db_dep
from backend.database.models import SubscriptionPlan
from backend.services.consumption_service import ConsumptionService
from backend.services.subscription_query_service import SubscriptionQueryService
from backend.services.subscription_service import SubscriptionService

from .dtos import CreateSubscriptionRequest, SuspendSubscriptionRequest, UpsertAddonRequest

router = APIRouter(prefix="/api/super-admin", tags=["super-admin"])

_ADMIN_SECRET = (os.getenv("ADMIN_SECRET") or "admin-secret-key").strip()


def _verify_secret(secret: str = Query(...)):
    if secret.strip() != _ADMIN_SECRET:
        raise HTTPException(status_code=401, detail="Invalid or missing secret")


# ── Dashboard y listados ───────────────────────────────────────────────────────

@router.get("/dashboard")
async def get_dashboard(
    _: None  = Depends(_verify_secret),
    db: Session = Depends(get_db_dep),
):
    query_svc = SubscriptionQueryService(db)
    revenue   = query_svc.get_revenue_summary()
    expiring  = query_svc.get_expiring_soon(days=7)
    return ok(
        data={
            "mrr": revenue.mrr,
            "arr": revenue.arr,
            "resumen_estado": {
                "activos":    revenue.activos,
                "vencidos":   revenue.vencidos,
                "suspendidos":revenue.suspendidos,
                "trials":     revenue.trials,
            },
            "breakdown_planes": revenue.breakdown,
            "proximos_a_vencer": [
                {
                    "tenant_id":      t.tenant_id,
                    "nombre":         t.nombre,
                    "plan":           t.plan_nombre,
                    "dias_restantes": t.dias_para_renovacion,
                }
                for t in expiring[:10]
            ],
        },
        message="Dashboard loaded",
    )


@router.get("/tenants")
async def list_tenants(
    _: None  = Depends(_verify_secret),
    db: Session = Depends(get_db_dep),
):
    tenants = SubscriptionQueryService(db).get_tenants_overview()
    return ok(
        data=[
            {
                "tenant_id":        t.tenant_id,
                "nombre":           t.nombre,
                "plan_id":          t.plan_id,
                "plan_nombre":      t.plan_nombre,
                "estado":           t.estado,
                "dias_restantes":   t.dias_para_renovacion,
                "consultas_usadas": t.consultas_usadas,
                "consultas_limite": t.consultas_limite,
                "pct_uso":          round(t.pct_uso * 100, 1),
                "mrr":              t.mrr,
            }
            for t in tenants
        ],
        message="Tenants listed",
    )


@router.get("/tenants/{tenant_id}")
async def get_tenant_detail(
    tenant_id: str,
    _: None  = Depends(_verify_secret),
    db: Session = Depends(get_db_dep),
):
    detail = SubscriptionQueryService(db).get_tenant_detail(tenant_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return ok(
        data={
            "tenant_id": detail.tenant_id,
            "nombre":    detail.nombre,
            "activo":    detail.activo,
            "plan": {
                "id":     detail.plan_id,
                "nombre": detail.plan_nombre,
                "precio": detail.plan_precio,
            },
            "suscripcion": {
                "estado":            detail.estado,
                "fecha_inicio":      detail.fecha_inicio.isoformat() if detail.fecha_inicio else None,
                "fecha_renovacion":  detail.fecha_renovacion.isoformat() if detail.fecha_renovacion else None,
                "ciclo":             detail.ciclo,
                "precio_pactado":    detail.precio_pactado,
            },
            "consumo": {
                "consultas_usadas": detail.consultas_usadas,
                "consultas_limite": detail.consultas_limite,
                "pct_uso":          round(detail.pct_uso * 100, 1),
            },
            "addons":                    detail.addons,
            "usuarios_activos":          detail.usuarios_activos,
            "sedes_activas":             detail.sedes_activas,
            "consumo_ultimos_3_meses":   detail.consumo_ultimos_3_meses,
        },
        message="Tenant detail loaded",
    )


# ── Gestión de suscripciones ──────────────────────────────────────────────────

@router.post("/tenants/{tenant_id}/subscription")
async def create_or_update_subscription(
    tenant_id: str,
    body: CreateSubscriptionRequest,
    _: None  = Depends(_verify_secret),
    db: Session = Depends(get_db_dep),
):
    if not body.plan_id:
        raise HTTPException(status_code=400, detail="plan_id is required")

    svc = SubscriptionService(db)
    try:
        sub = svc.create_subscription(
            tenant_id=tenant_id,
            plan_id=body.plan_id,
            ciclo=body.ciclo,
            precio_pactado=body.precio_pactado,
            notas=body.notas,
        )
        message = "Subscription created/updated"
    except ValueError as e:
        err = str(e)
        if "not found" in err.lower():
            raise HTTPException(status_code=404, detail=err)
        if "ya tiene suscripción" in err:
            try:
                sub = svc.update_plan(
                    tenant_id=tenant_id,
                    plan_id=body.plan_id,
                    precio_pactado=body.precio_pactado,
                )
                message = "Subscription updated"
            except ValueError as e2:
                raise HTTPException(status_code=400, detail=str(e2))
        else:
            raise HTTPException(status_code=400, detail=err)

    return ok(
        data={
            "subscription_id":  sub.id,
            "plan_id":          sub.plan_id,
            "estado":           sub.estado,
            "fecha_renovacion": sub.fecha_renovacion.isoformat(),
        },
        message=message,
    )


@router.patch("/tenants/{tenant_id}/subscription/suspend")
async def suspend_subscription(
    tenant_id: str,
    body: SuspendSubscriptionRequest,
    _: None  = Depends(_verify_secret),
    db: Session = Depends(get_db_dep),
):
    try:
        sub = SubscriptionService(db).suspend_tenant(tenant_id=tenant_id, reason=body.reason)
    except ValueError as e:
        err = str(e)
        if "No subscription found" in err:
            raise HTTPException(status_code=404, detail=f"Tenant {tenant_id} no tiene suscripcion activa")
        raise HTTPException(status_code=400, detail=err)
    return ok(
        data={"estado": sub.estado, "updated_at": sub.updated_at.isoformat()},
        message="Subscription suspended",
    )


@router.patch("/tenants/{tenant_id}/subscription/activate")
async def activate_subscription(
    tenant_id: str,
    _: None  = Depends(_verify_secret),
    db: Session = Depends(get_db_dep),
):
    try:
        sub = SubscriptionService(db).activate_tenant(tenant_id=tenant_id)
    except ValueError as e:
        err = str(e)
        if "No subscription found" in err:
            raise HTTPException(status_code=404, detail=f"Tenant {tenant_id} no tiene suscripcion")
        raise HTTPException(status_code=400, detail=err)
    return ok(
        data={"estado": sub.estado, "fecha_renovacion": sub.fecha_renovacion.isoformat()},
        message="Subscription activated",
    )


# ── Consumo IA y add-ons ──────────────────────────────────────────────────────

@router.get("/tenants/{tenant_id}/consumption")
async def get_tenant_consumption(
    tenant_id: str,
    year:  int = Query(None),
    month: int = Query(None),
    _: None  = Depends(_verify_secret),
    db: Session = Depends(get_db_dep),
):
    now   = datetime.now(timezone.utc)
    usage = ConsumptionService(db).get_monthly_usage(
        tenant_id,
        year  or now.year,
        month or now.month,
    )
    return ok(data=usage, message="Consumption loaded")


@router.put("/tenants/{tenant_id}/addons/{addon_code}")
async def upsert_addon(
    tenant_id:  str,
    addon_code: str,
    body: UpsertAddonRequest,
    _: None  = Depends(_verify_secret),
    db: Session = Depends(get_db_dep),
):
    try:
        addon = SubscriptionService(db).upsert_addon(
            tenant_id=tenant_id,
            addon_code=addon_code,
            activo=body.activo,
            precio_mes=body.precio_mes,
            limite_mes=body.limite_mes,
            notas=body.notas,
        )
    except ValueError as e:
        err = str(e)
        if "not found" in err.lower():
            raise HTTPException(status_code=404, detail=err)
        raise HTTPException(status_code=400, detail=err)
    return ok(
        data={
            "addon_code": addon.addon_code,
            "activo":     addon.activo,
            "precio_mes": float(addon.precio_mes),
            "limite_mes": addon.limite_mes,
        },
        message="Addon upserted",
    )


# ── Catálogo de planes ────────────────────────────────────────────────────────

@router.get("/plans")
async def list_plans(
    _: None  = Depends(_verify_secret),
    db: Session = Depends(get_db_dep),
):
    plans = (
        db.query(SubscriptionPlan)
        .filter(SubscriptionPlan.activo)
        .order_by(SubscriptionPlan.orden)
        .all()
    )
    return ok(
        data=[
            {
                "id":               p.id,
                "nombre":           p.nombre,
                "precio_mes":       float(p.precio_mes),
                "max_usuarios":     p.max_usuarios,
                "max_sedes":        p.max_sedes,
                "max_agentes":      p.max_agentes,
                "max_consultas_ia": p.max_consultas_ia,
                "incluye_sunat":    p.incluye_sunat,
                "incluye_api":      p.incluye_api,
                "incluye_sheets":   p.incluye_sheets,
            }
            for p in plans
        ],
        message="Plans listed",
    )
