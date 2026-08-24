"""
Middleware de validación de cuota — dependency factory (SOLID-D)
Valida que el tenant esté dentro de cuota antes de acceder a endpoints de IA.
"""

from fastapi import HTTPException, Depends, status
from sqlalchemy.orm import Session

from backend.database.connection import get_db_dep
from backend.middleware.role_guard import require_jwt
from backend.services.consumption_service import ConsumptionService


def require_quota():
    """Dependency factory: valida cuota del tenant.

    Uso en routers:
        @router.post("/api/agents/chat")
        async def chat(..., _=Depends(require_quota()), ...):
            ...

    Levanta:
        - HTTPException(402): suscripción vencida o suspendida
        - HTTPException(429): cuota de IA alcanzada
    """
    async def _check(
        payload: dict = Depends(require_jwt),
        db: Session = Depends(get_db_dep),
    ):
        tenant_id = payload.get("tenant_id")
        if not tenant_id:
            raise HTTPException(status_code=401, detail="No tenant_id in token")

        svc = ConsumptionService(db)
        status_check = svc.check_quota(tenant_id)

        # Suscripción inactiva
        if not status_check.plan_activo:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail="Suscripción vencida o suspendida.",
            )

        # Cuota alcanzada
        if status_check.limit and status_check.used >= status_check.limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Cuota IA del mes alcanzada ({status_check.used}/{status_check.limit}).",
            )

    return _check
