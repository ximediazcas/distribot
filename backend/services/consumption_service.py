"""
Servicio de consumo IA — write side (SOLID-S, SOLID-D)
Responsabilidad única: registrar y validar cuota de consumo IA.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import func, extract, text
import threading

from backend.database.models import (
    TenantSubscription,
    SubscriptionPlan,
    AIConsumptionDaily,
)

# Cache in-process de check_quota con TTL de 5 minutos
_quota_cache: dict[str, tuple[datetime, 'QuotaStatus']] = {}
_quota_cache_lock = threading.Lock()
_QUOTA_CACHE_TTL = timedelta(minutes=5)


@dataclass
class QuotaStatus:
    """Estado de cuota del tenant."""
    ok: bool              # Si está dentro de cuota
    used: int             # Consultas usadas este mes
    limit: int | None     # Límite del plan (None = ilimitado)
    pct: float            # Porcentaje usado (0.0 - 1.0)
    plan_activo: bool     # Si suscripción está activa


class ConsumptionService:
    """Gestiona registro y validación de consumo IA."""

    def __init__(self, db: Session):
        self.db = db

    def record(
        self,
        tenant_id: str,
        agente: str,
        tokens_in: int = 0,
        tokens_out: int = 0,
        costo_usd: float = 0.0,
    ) -> None:
        """Registrar consumo IA en Data Mart (UPSERT no-blocking).

        Args:
            tenant_id: ID del tenant
            agente: nombre del agente (commercial, financial, logistics, analytics, orchestrator, legacy)
            tokens_in: tokens del prompt
            tokens_out: tokens de la respuesta
            costo_usd: costo estimado en USD

        Nota: Este método es idempotente. Se ejecuta normalmente en background.
        """
        today = datetime.utcnow().date()

        # UPSERT usando ON CONFLICT DO UPDATE con parámetros seguros contra SQL injection
        self.db.execute(
            text("""
                INSERT INTO ai_consumption_daily (tenant_id, fecha, agente, consultas, tokens_in, tokens_out, costo_usd)
                VALUES (:tenant_id, :fecha, :agente, 1, :tokens_in, :tokens_out, :costo_usd)
                ON CONFLICT (tenant_id, fecha, agente) DO UPDATE SET
                    consultas = ai_consumption_daily.consultas + 1,
                    tokens_in = ai_consumption_daily.tokens_in + :tokens_in,
                    tokens_out = ai_consumption_daily.tokens_out + :tokens_out,
                    costo_usd = ai_consumption_daily.costo_usd + :costo_usd
            """),
            {
                "tenant_id": tenant_id,
                "fecha": today,
                "agente": agente,
                "tokens_in": tokens_in,
                "tokens_out": tokens_out,
                "costo_usd": costo_usd,
            },
        )
        self.db.commit()

    def get_monthly_usage(
        self,
        tenant_id: str,
        year: int,
        month: int,
    ) -> dict:
        """Obtener consumo del mes (suma de todos los agentes).

        Args:
            tenant_id: ID del tenant
            year: año (2026)
            month: mes (1-12)

        Returns:
            {
                "consultas": int,
                "tokens_in": int,
                "tokens_out": int,
                "costo_usd": float,
                "por_agente": { "commercial": {...}, ... }
            }
        """
        # Suma por agente
        por_agente = self.db.query(
            AIConsumptionDaily.agente,
            func.sum(AIConsumptionDaily.consultas).label("consultas"),
            func.sum(AIConsumptionDaily.tokens_in).label("tokens_in"),
            func.sum(AIConsumptionDaily.tokens_out).label("tokens_out"),
            func.sum(AIConsumptionDaily.costo_usd).label("costo_usd"),
        ).filter(
            AIConsumptionDaily.tenant_id == tenant_id,
            extract("year", AIConsumptionDaily.fecha) == year,
            extract("month", AIConsumptionDaily.fecha) == month,
        ).group_by(AIConsumptionDaily.agente).all()

        # Suma total
        total_consultas = sum(row.consultas or 0 for row in por_agente)
        total_tokens_in = sum(row.tokens_in or 0 for row in por_agente)
        total_tokens_out = sum(row.tokens_out or 0 for row in por_agente)
        total_costo = sum(float(row.costo_usd or 0) for row in por_agente)

        return {
            "consultas": total_consultas,
            "tokens_in": total_tokens_in,
            "tokens_out": total_tokens_out,
            "costo_usd": total_costo,
            "por_agente": {
                row.agente: {
                    "consultas": row.consultas or 0,
                    "tokens_in": row.tokens_in or 0,
                    "tokens_out": row.tokens_out or 0,
                    "costo_usd": float(row.costo_usd or 0),
                }
                for row in por_agente
            },
        }

    def check_quota(self, tenant_id: str) -> QuotaStatus:
        """Validar si el tenant está dentro de cuota este mes.
        Cachea resultado en memoria con TTL de 5 minutos.

        Args:
            tenant_id: ID del tenant

        Returns:
            QuotaStatus con estado de cuota
        """
        now = datetime.utcnow()

        # Verificar cache
        with _quota_cache_lock:
            if tenant_id in _quota_cache:
                cache_time, cached_result = _quota_cache[tenant_id]
                if now - cache_time < _QUOTA_CACHE_TTL:
                    return cached_result

        # Cache miss o expirado: consultar DB
        subscription = self.db.query(TenantSubscription).filter(
            TenantSubscription.tenant_id == tenant_id
        ).first()

        if not subscription or subscription.estado != "activo":
            result = QuotaStatus(
                ok=False,
                used=0,
                limit=None,
                pct=0.0,
                plan_activo=False,
            )
            with _quota_cache_lock:
                _quota_cache[tenant_id] = (now, result)
            return result

        # Obtener plan
        plan = self.db.query(SubscriptionPlan).filter(
            SubscriptionPlan.id == subscription.plan_id
        ).first()

        if not plan:
            result = QuotaStatus(ok=False, used=0, limit=None, pct=0.0, plan_activo=False)
            with _quota_cache_lock:
                _quota_cache[tenant_id] = (now, result)
            return result

        limit = plan.max_consultas_ia
        if limit is None:  # Ilimitado
            result = QuotaStatus(ok=True, used=0, limit=None, pct=0.0, plan_activo=True)
            with _quota_cache_lock:
                _quota_cache[tenant_id] = (now, result)
            return result

        # Contar consultas este mes
        used = self.db.query(func.sum(AIConsumptionDaily.consultas)).filter(
            AIConsumptionDaily.tenant_id == tenant_id,
            extract("year", AIConsumptionDaily.fecha) == now.year,
            extract("month", AIConsumptionDaily.fecha) == now.month,
        ).scalar() or 0

        pct = float(used) / float(limit) if limit > 0 else 0.0
        ok = used < limit

        result = QuotaStatus(
            ok=ok,
            used=int(used),
            limit=int(limit),
            pct=pct,
            plan_activo=True,
        )

        # Guardar en cache
        with _quota_cache_lock:
            _quota_cache[tenant_id] = (now, result)

        return result
