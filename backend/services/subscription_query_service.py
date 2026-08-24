"""
Servicio de queries de suscripciones — read side (CQRS, SOLID-S)
Responsabilidad única: queries analíticas para dashboards y reportes.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session
from sqlalchemy import func, extract

from backend.database.models import (
    Tenant,
    TenantSubscription,
    SubscriptionPlan,
    AddonSubscription,
    AIConsumptionDaily,
    User,
    Sede,
)


@dataclass
class TenantSummaryDTO:
    """Resumen de un tenant para listado."""
    tenant_id: str
    nombre: str
    plan_id: str
    plan_nombre: str
    estado: str  # activo | trial | vencido | suspendido
    fecha_renovacion: datetime
    dias_para_renovacion: int
    consultas_usadas: int
    consultas_limite: int | None
    pct_uso: float  # 0.0 - 1.0
    mrr: float  # ingresos mensuales recurrentes


@dataclass
class TenantDetailDTO:
    """Detalle completo de un tenant."""
    tenant_id: str
    nombre: str
    activo: bool
    plan_id: str
    plan_nombre: str
    plan_precio: float
    estado: str
    fecha_inicio: datetime
    fecha_renovacion: datetime
    ciclo: str
    precio_pactado: float | None
    consultas_usadas: int
    consultas_limite: int | None
    pct_uso: float
    addons: list[dict] = field(default_factory=list)
    usuarios_activos: int = 0
    sedes_activas: int = 0
    consumo_ultimos_3_meses: list[dict] = field(default_factory=list)


@dataclass
class RevenueSummaryDTO:
    """Resumen de ingresos globales."""
    mrr: float  # ingresos mensuales recurrentes en S/
    arr: float  # ingresos anuales recurrentes (MRR × 12)
    activos: int
    vencidos: int
    suspendidos: int
    trials: int
    breakdown: dict  # {plan_id: {count, revenue}}


class SubscriptionQueryService:
    """Queries de suscripciones (read-only)."""

    def __init__(self, db: Session):
        self.db = db

    def get_tenants_overview(self) -> list[TenantSummaryDTO]:
        """Lista global de tenants con resumen de suscripción.

        Orden: primero vencidos/suspendidos, luego por % de uso desc.

        Returns:
            Lista de TenantSummaryDTO
        """
        now = datetime.now(timezone.utc)
        results = []

        # 1. Query base: tenants con suscripciones (outerjoin por si hay tenants sin suscripción)
        tenants_query = self.db.query(
            Tenant.id,
            Tenant.nombre,
            TenantSubscription.plan_id,
            TenantSubscription.estado,
            TenantSubscription.fecha_renovacion,
            TenantSubscription.precio_pactado,
        ).outerjoin(
            TenantSubscription, Tenant.id == TenantSubscription.tenant_id
        ).all()

        # 2. Query de planes por map de plan_id
        plan_map = {}
        for plan in self.db.query(SubscriptionPlan).all():
            plan_map[plan.id] = {
                "nombre": plan.nombre,
                "precio_mes": float(plan.precio_mes or 0),
                "max_consultas_ia": plan.max_consultas_ia,
            }

        # 3. Query de consumo por tenant este mes
        try:
            consumption = self.db.query(
                AIConsumptionDaily.tenant_id,
                func.coalesce(func.sum(AIConsumptionDaily.consultas), 0).label("total"),
            ).filter(
                extract("year", AIConsumptionDaily.fecha) == now.year,
                extract("month", AIConsumptionDaily.fecha) == now.month,
            ).group_by(AIConsumptionDaily.tenant_id).all()
            consumption_map = {c[0]: int(c[1]) for c in consumption}
        except Exception:
            consumption_map = {}

        # 4. Combina resultados
        for t_id, t_nombre, plan_id, t_estado, t_fecha_renov, t_precio_pactado in tenants_query:
            plan_info = plan_map.get(plan_id, {
                "nombre": "Sin plan",
                "precio_mes": 0,
                "max_consultas_ia": None,
            })

            dias_para = (t_fecha_renov - now).days if t_fecha_renov else 0
            limit = plan_info.get("max_consultas_ia")
            used = consumption_map.get(t_id, 0)
            pct = float(used) / float(limit) if limit and limit > 0 else 0.0
            mrr = float(t_precio_pactado or plan_info.get("precio_mes", 0))

            results.append(TenantSummaryDTO(
                tenant_id=t_id,
                nombre=t_nombre,
                plan_id=plan_id or "N/A",
                plan_nombre=plan_info.get("nombre", "Sin plan"),
                estado=t_estado or "sin_suscripcion",
                fecha_renovacion=t_fecha_renov or now,
                dias_para_renovacion=dias_para,
                consultas_usadas=used,
                consultas_limite=limit,
                pct_uso=pct,
                mrr=mrr,
            ))

        # Ordenar: vencidos/suspendidos primero, luego por % desc
        results.sort(
            key=lambda x: (
                0 if x.estado in ("suspendido", "vencido") else 1,
                -x.pct_uso,
            )
        )

        return results

    def get_tenant_detail(self, tenant_id: str) -> TenantDetailDTO | None:
        """Detalle completo de un tenant.

        Args:
            tenant_id: ID del tenant

        Returns:
            TenantDetailDTO o None
        """
        tenant = self.db.query(Tenant).filter(Tenant.id == tenant_id).first()
        if not tenant:
            return None

        subscription = self.db.query(TenantSubscription).filter(
            TenantSubscription.tenant_id == tenant_id
        ).first()

        plan = None
        plan_id = "N/A"
        plan_nombre = "Sin plan"
        plan_precio = 0.0
        estado = "sin_suscripcion"
        fecha_inicio = None
        fecha_renovacion = None
        ciclo = "mensual"
        precio_pactado = None

        if subscription:
            plan = self.db.query(SubscriptionPlan).filter(
                SubscriptionPlan.id == subscription.plan_id
            ).first()
            if plan:
                plan_id = plan.id
                plan_nombre = plan.nombre
                plan_precio = float(plan.precio_mes)
            estado = subscription.estado
            fecha_inicio = subscription.fecha_inicio
            fecha_renovacion = subscription.fecha_renovacion
            ciclo = subscription.ciclo
            precio_pactado = subscription.precio_pactado

        # Consumo este mes
        now = datetime.now(timezone.utc)
        consultas_usadas = self.db.query(
            func.sum(AIConsumptionDaily.consultas)
        ).filter(
            AIConsumptionDaily.tenant_id == tenant_id,
            extract("year", AIConsumptionDaily.fecha) == now.year,
            extract("month", AIConsumptionDaily.fecha) == now.month,
        ).scalar() or 0

        consultas_limite = plan.max_consultas_ia if plan else None
        pct_uso = float(consultas_usadas) / float(consultas_limite) if consultas_limite and consultas_limite > 0 else 0.0

        # Add-ons
        addons = self.db.query(AddonSubscription).filter(
            AddonSubscription.tenant_id == tenant_id
        ).all()
        addons_list = [
            {
                "code": a.addon_code,
                "activo": a.activo,
                "precio_mes": float(a.precio_mes),
                "limite_mes": a.limite_mes,
            }
            for a in addons
        ]

        # Usuarios activos
        usuarios_activos = self.db.query(func.count(User.id)).filter(
            User.tenant_id == tenant_id,
            User.activo,
        ).scalar() or 0

        # Sedes activas
        sedes_activas = self.db.query(func.count(Sede.id)).filter(
            Sede.tenant_id == tenant_id,
            Sede.activo,
        ).scalar() or 0

        # Consumo últimos 3 meses (por día)
        consumo_ultimos_3m = self.db.query(
            AIConsumptionDaily.fecha,
            func.sum(AIConsumptionDaily.consultas).label("consultas"),
            func.sum(AIConsumptionDaily.tokens_in).label("tokens_in"),
            func.sum(AIConsumptionDaily.tokens_out).label("tokens_out"),
            func.sum(AIConsumptionDaily.costo_usd).label("costo_usd"),
        ).filter(
            AIConsumptionDaily.tenant_id == tenant_id,
            AIConsumptionDaily.fecha >= now - timedelta(days=90),
        ).group_by(AIConsumptionDaily.fecha).order_by(AIConsumptionDaily.fecha).all()

        consumo_list = [
            {
                "fecha": row.fecha.strftime("%Y-%m-%d"),
                "consultas": row.consultas or 0,
                "tokens_in": row.tokens_in or 0,
                "tokens_out": row.tokens_out or 0,
                "costo_usd": float(row.costo_usd or 0),
            }
            for row in consumo_ultimos_3m
        ]

        return TenantDetailDTO(
            tenant_id=tenant_id,
            nombre=tenant.nombre,
            activo=tenant.activo,
            plan_id=plan_id,
            plan_nombre=plan_nombre,
            plan_precio=plan_precio,
            estado=estado,
            fecha_inicio=fecha_inicio,
            fecha_renovacion=fecha_renovacion,
            ciclo=ciclo,
            precio_pactado=float(precio_pactado) if precio_pactado else None,
            consultas_usadas=int(consultas_usadas),
            consultas_limite=int(consultas_limite) if consultas_limite else None,
            pct_uso=pct_uso,
            addons=addons_list,
            usuarios_activos=int(usuarios_activos),
            sedes_activas=int(sedes_activas),
            consumo_ultimos_3_meses=consumo_list,
        )

    def get_revenue_summary(self) -> RevenueSummaryDTO:
        """Resumen de ingresos globales.

        Returns:
            RevenueSummaryDTO con MRR, ARR, breakdown por plan
        """
        suscripciones = self.db.query(
            TenantSubscription.estado,
            SubscriptionPlan.id.label("plan_id"),
            SubscriptionPlan.nombre.label("plan_nombre"),
            TenantSubscription.precio_pactado,
            SubscriptionPlan.precio_mes,
        ).outerjoin(
            SubscriptionPlan, TenantSubscription.plan_id == SubscriptionPlan.id
        ).all()

        mrr = 0.0
        activos = 0
        vencidos = 0
        suspendidos = 0
        trials = 0
        breakdown = {}

        for row in suscripciones:
            estado = row[0]
            plan_id = row[1]
            plan_nombre = row[2]
            precio_pactado = row[3]
            precio_mes = row[4]

            if estado == "activo":
                activos += 1
                precio = float(precio_pactado or precio_mes or 0)
                mrr += precio
            elif estado == "vencido":
                vencidos += 1
            elif estado == "suspendido":
                suspendidos += 1
            elif estado == "trial":
                trials += 1

            # Breakdown por plan
            if plan_id not in breakdown:
                breakdown[plan_id] = {
                    "nombre": plan_nombre or "Sin plan",
                    "count": 0,
                    "revenue": 0.0,
                }
            breakdown[plan_id]["count"] += 1
            if estado == "activo":
                breakdown[plan_id]["revenue"] += float(precio_pactado or precio_mes or 0)

        arr = mrr * 12

        return RevenueSummaryDTO(
            mrr=mrr,
            arr=arr,
            activos=activos,
            vencidos=vencidos,
            suspendidos=suspendidos,
            trials=trials,
            breakdown=breakdown,
        )

    def get_expiring_soon(self, days: int = 7) -> list[TenantSummaryDTO]:
        """Tenants con suscripción venciendo en los próximos N días.

        Args:
            days: días hacia el futuro (default 7)

        Returns:
            Lista de TenantSummaryDTO ordenada por fecha renovación
        """
        now = datetime.now(timezone.utc)
        future = now + timedelta(days=days)

        query = self.db.query(
            Tenant.id,
            Tenant.nombre,
            SubscriptionPlan.id.label("plan_id"),
            SubscriptionPlan.nombre.label("plan_nombre"),
            SubscriptionPlan.precio_mes,
            TenantSubscription.estado,
            TenantSubscription.fecha_renovacion,
            TenantSubscription.precio_pactado,
        ).join(
            TenantSubscription, Tenant.id == TenantSubscription.tenant_id
        ).join(
            SubscriptionPlan, TenantSubscription.plan_id == SubscriptionPlan.id
        ).filter(
            TenantSubscription.estado == "activo",
            TenantSubscription.fecha_renovacion.between(now, future),
        ).order_by(TenantSubscription.fecha_renovacion.asc())

        results = []
        for row in query.all():
            dias_para = (row.fecha_renovacion - now).days
            results.append(TenantSummaryDTO(
                tenant_id=row.id,
                nombre=row.nombre,
                plan_id=row.plan_id,
                plan_nombre=row.plan_nombre,
                estado=row.estado,
                fecha_renovacion=row.fecha_renovacion,
                dias_para_renovacion=dias_para,
                consultas_usadas=0,
                consultas_limite=None,
                pct_uso=0.0,
                mrr=float(row.precio_pactado or row.precio_mes),
            ))

        return results

    def get_daily_consumption_chart(
        self,
        tenant_id: str,
        days: int = 30,
    ) -> list[dict]:
        """Datos para gráfico de consumo (últimos N días).

        Args:
            tenant_id: ID del tenant
            days: número de días hacia atrás (default 30)

        Returns:
            Lista de dict: [{"fecha": "2026-05-02", "consultas": 10, "costo_usd": 0.05}, ...]
        """
        now = datetime.now(timezone.utc)
        since = now - timedelta(days=days)

        rows = self.db.query(
            AIConsumptionDaily.fecha,
            func.sum(AIConsumptionDaily.consultas).label("consultas"),
            func.sum(AIConsumptionDaily.costo_usd).label("costo_usd"),
        ).filter(
            AIConsumptionDaily.tenant_id == tenant_id,
            AIConsumptionDaily.fecha >= since,
        ).group_by(AIConsumptionDaily.fecha).order_by(AIConsumptionDaily.fecha).all()

        return [
            {
                "fecha": row.fecha.strftime("%Y-%m-%d"),
                "consultas": row.consultas or 0,
                "costo_usd": float(row.costo_usd or 0),
            }
            for row in rows
        ]
