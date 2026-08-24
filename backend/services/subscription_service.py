"""
Servicio de suscripciones — write side (SOLID-S, SOLID-D)
Responsabilidad única: gestionar ciclo de vida de suscripciones + add-ons.
"""

from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from backend.database.models import (
    Tenant,
    SubscriptionPlan,
    TenantSubscription,
    AddonSubscription,
    AuditLog,
)


class SubscriptionService:
    """Gestiona suscripciones de tenants."""

    def __init__(self, db: Session):
        self.db = db

    def create_subscription(
        self,
        tenant_id: str,
        plan_id: str,
        ciclo: str = "mensual",
        precio_pactado: float | None = None,
        notas: str = "",
        usuario_id: int | None = None,
    ) -> TenantSubscription:
        """Crear suscripción para un tenant (ACID).

        Args:
            tenant_id: ID del tenant
            plan_id: ID del plan (ej: 'starter', 'comercial', etc)
            ciclo: 'mensual' o 'anual'
            precio_pactado: puede diferir por descuentos; si None, se usa precio base
            notas: observaciones internas
            usuario_id: usuario que crea la suscripción (para audit)

        Returns:
            TenantSubscription creada
        """
        # Verifica que el tenant exista
        tenant = self.db.query(Tenant).filter(Tenant.id == tenant_id).first()
        if not tenant:
            raise ValueError(f"Tenant {tenant_id} not found")

        # Verifica que no exista suscripción activa con lock pesimista (SELECT FOR UPDATE)
        existing = self.db.query(TenantSubscription).filter(
            TenantSubscription.tenant_id == tenant_id
        ).with_for_update().first()
        if existing and existing.estado not in ("vencido", "suspendido"):
            raise ValueError(f"Tenant {tenant_id} ya tiene suscripción activa")

        # Obtiene el plan
        plan = self.db.query(SubscriptionPlan).filter(
            SubscriptionPlan.id == plan_id
        ).first()
        if not plan:
            raise ValueError(f"Plan {plan_id} not found")

        # Calcula fechas
        fecha_inicio = datetime.now(timezone.utc)
        if ciclo == "anual":
            fecha_renovacion = fecha_inicio + timedelta(days=365)
        else:
            fecha_renovacion = fecha_inicio + timedelta(days=30)

        # Usa precio del plan si no se proporciona descuento
        _precio_pactado = float(precio_pactado) if precio_pactado else float(plan.precio_mes)

        # Transacción: crea suscripción + actualiza tenant + audit
        try:
            subscription = TenantSubscription(
                tenant_id=tenant_id,
                plan_id=plan_id,
                estado="activo",
                fecha_inicio=fecha_inicio,
                fecha_renovacion=fecha_renovacion,
                ciclo=ciclo,
                precio_pactado=_precio_pactado,
                notas=notas,
            )
            self.db.add(subscription)

            # Actualiza tenant.plan
            tenant.plan = plan_id
            tenant.activo = True

            # Registra en audit log
            audit = AuditLog(
                tenant_id=tenant_id,
                usuario_id=usuario_id,
                accion="crear",
                tabla="tenant_subscriptions",
                registro_id=None,  # Se asigna después del flush
                datos_anteriores=None,
                datos_nuevos={
                    "plan_id": plan_id,
                    "estado": "activo",
                    "ciclo": ciclo,
                    "precio_pactado": _precio_pactado,
                },
                fuente="crud",
            )
            self.db.add(audit)

            self.db.flush()
            # Actualiza audit con subscription.id
            audit.registro_id = subscription.id
            self.db.commit()

            return subscription
        except IntegrityError as e:
            self.db.rollback()
            raise ValueError(f"Error creating subscription: {str(e)}")

    def update_plan(
        self,
        tenant_id: str,
        plan_id: str,
        precio_pactado: float | None = None,
        usuario_id: int | None = None,
    ) -> TenantSubscription:
        """Actualizar plan de suscripción (savepoint ACID).

        Args:
            tenant_id: ID del tenant
            plan_id: nuevo plan
            precio_pactado: opcional, precio con descuento
            usuario_id: usuario que actualiza

        Returns:
            TenantSubscription actualizada
        """
        savepoint = self.db.begin_nested()

        try:
            subscription = self.db.query(TenantSubscription).filter(
                TenantSubscription.tenant_id == tenant_id
            ).with_for_update().first()
            if not subscription:
                raise ValueError(f"No subscription found for tenant {tenant_id}")

            plan = self.db.query(SubscriptionPlan).filter(
                SubscriptionPlan.id == plan_id
            ).first()
            if not plan:
                raise ValueError(f"Plan {plan_id} not found")

            # Datos anteriores para audit
            old_data = {
                "plan_id": subscription.plan_id,
                "precio_pactado": float(subscription.precio_pactado or 0),
            }

            # Actualiza
            subscription.plan_id = plan_id
            if precio_pactado is not None:
                subscription.precio_pactado = float(precio_pactado)
            else:
                subscription.precio_pactado = float(plan.precio_mes)
            subscription.updated_at = func.now()

            # Actualiza tenant
            tenant = self.db.query(Tenant).filter(Tenant.id == tenant_id).first()
            if tenant:
                tenant.plan = plan_id

            # Audit
            audit = AuditLog(
                tenant_id=tenant_id,
                usuario_id=usuario_id,
                accion="actualizar",
                tabla="tenant_subscriptions",
                registro_id=subscription.id,
                datos_anteriores=old_data,
                datos_nuevos={
                    "plan_id": plan_id,
                    "precio_pactado": float(subscription.precio_pactado),
                },
                fuente="crud",
            )
            self.db.add(audit)
            self.db.commit()
            savepoint.commit()

            return subscription
        except Exception as e:
            savepoint.rollback()
            self.db.rollback()
            raise ValueError(f"Error updating plan: {str(e)}")

    def suspend_tenant(
        self,
        tenant_id: str,
        reason: str = "",
        usuario_id: int | None = None,
    ) -> TenantSubscription:
        """Suspender suscripción y desactivar tenant (ACID).

        Args:
            tenant_id: ID del tenant
            reason: razón de la suspensión
            usuario_id: usuario que suspende

        Returns:
            TenantSubscription suspendida
        """
        subscription = self.db.query(TenantSubscription).filter(
            TenantSubscription.tenant_id == tenant_id
        ).with_for_update().first()
        if not subscription:
            raise ValueError(f"No subscription found for tenant {tenant_id}")

        try:
            # Cambiar estado
            subscription.estado = "suspendido"
            subscription.notas = (subscription.notas or "") + f"\n[SUSPENDIDO] {reason}"
            subscription.updated_at = func.now()

            # Desactivar tenant
            tenant = self.db.query(Tenant).filter(Tenant.id == tenant_id).first()
            if tenant:
                tenant.activo = False

            # Audit
            audit = AuditLog(
                tenant_id=tenant_id,
                usuario_id=usuario_id,
                accion="suspender",
                tabla="tenant_subscriptions",
                registro_id=subscription.id,
                datos_anteriores={"estado": "activo"},
                datos_nuevos={"estado": "suspendido", "razon": reason},
                fuente="crud",
            )
            self.db.add(audit)
            self.db.commit()

            return subscription
        except Exception as e:
            self.db.rollback()
            raise ValueError(f"Error suspending tenant: {str(e)}")

    def activate_tenant(
        self,
        tenant_id: str,
        usuario_id: int | None = None,
    ) -> TenantSubscription:
        """Reactivar suscripción y tenant (ACID).

        Args:
            tenant_id: ID del tenant
            usuario_id: usuario que reactiva

        Returns:
            TenantSubscription reactivada
        """
        subscription = self.db.query(TenantSubscription).filter(
            TenantSubscription.tenant_id == tenant_id
        ).with_for_update().first()
        if not subscription:
            raise ValueError(f"No subscription found for tenant {tenant_id}")

        try:
            # Cambiar estado
            subscription.estado = "activo"
            subscription.updated_at = func.now()

            # Si fecha_renovacion está en el pasado, extender + 1 mes
            if subscription.fecha_renovacion < datetime.now(timezone.utc):
                subscription.fecha_renovacion = datetime.now(timezone.utc) + timedelta(days=30)

            # Reactivar tenant
            tenant = self.db.query(Tenant).filter(Tenant.id == tenant_id).first()
            if tenant:
                tenant.activo = True

            # Audit
            audit = AuditLog(
                tenant_id=tenant_id,
                usuario_id=usuario_id,
                accion="activar",
                tabla="tenant_subscriptions",
                registro_id=subscription.id,
                datos_anteriores={"estado": "suspendido"},
                datos_nuevos={"estado": "activo"},
                fuente="crud",
            )
            self.db.add(audit)
            self.db.commit()

            return subscription
        except Exception as e:
            self.db.rollback()
            raise ValueError(f"Error activating tenant: {str(e)}")

    def upsert_addon(
        self,
        tenant_id: str,
        addon_code: str,
        activo: bool = True,
        precio_mes: float = 0.0,
        limite_mes: int | None = None,
        notas: str = "",
    ) -> AddonSubscription:
        """Crear o actualizar add-on para tenant.

        Args:
            tenant_id: ID del tenant
            addon_code: código único (sunat, google_sheets, etc)
            activo: si está habilitado
            precio_mes: precio mensual
            limite_mes: límite de uso (ej: 100 para SUNAT); None = ilimitado
            notas: notas internas

        Returns:
            AddonSubscription creada o actualizada
        """
        addon = self.db.query(AddonSubscription).filter(
            AddonSubscription.tenant_id == tenant_id,
            AddonSubscription.addon_code == addon_code,
        ).first()

        try:
            if addon:
                # Actualizar
                addon.activo = activo
                addon.precio_mes = float(precio_mes)
                addon.limite_mes = limite_mes
                addon.notas = notas
            else:
                # Crear
                addon = AddonSubscription(
                    tenant_id=tenant_id,
                    addon_code=addon_code,
                    activo=activo,
                    precio_mes=float(precio_mes),
                    limite_mes=limite_mes,
                    notas=notas,
                )
                self.db.add(addon)

            self.db.commit()
            return addon
        except IntegrityError as e:
            self.db.rollback()
            raise ValueError(f"Error upserting addon: {str(e)}")

    def get_plan_limits(self, plan_id: str) -> SubscriptionPlan | None:
        """Obtener límites de un plan.

        Args:
            plan_id: ID del plan

        Returns:
            SubscriptionPlan o None si no existe
        """
        return self.db.query(SubscriptionPlan).filter(
            SubscriptionPlan.id == plan_id,
            SubscriptionPlan.activo,
        ).first()
