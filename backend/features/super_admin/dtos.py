from pydantic import BaseModel


class CreateSubscriptionRequest(BaseModel):
    plan_id:        str
    ciclo:          str   = "mensual"
    precio_pactado: float | None = None
    notas:          str   = ""


class SuspendSubscriptionRequest(BaseModel):
    reason: str = "Suspendido por super-admin"


class UpsertAddonRequest(BaseModel):
    activo:     bool       = True
    precio_mes: float      = 0.0
    limite_mes: int | None = None
    notas:      str        = ""
