from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.core.dependencies import require_jwt
from backend.core.responses import ok
from backend.database.connection import db_session, get_db
from backend.agents.agent_context import AgentContext
from backend.services.consumption_service import ConsumptionService

from .dtos import ChatRequest

router = APIRouter(prefix="/api/agents", tags=["agents"])

_ROL_AGENTE = {
    "ventas":    "commercial",
    "finanzas":  "financial",
    "logistica": "logistics",
    "gerencia":  "analytics",
    "operador":  "logistics",
}


def _record_consumption_bg(tenant_id: str, agente: str, tokens_in: int, tokens_out: int, costo_usd: float = 0.0):
    """Registra consumo IA en background (abre su propia sesion)."""
    with db_session() as db:
        ConsumptionService(db).record(tenant_id, agente, tokens_in, tokens_out, costo_usd)


@router.post("/chat")
async def chat(
    body:             ChatRequest,
    payload:          dict            = Depends(require_jwt),
    db:               Session         = Depends(get_db),
    background_tasks: BackgroundTasks = BackgroundTasks(),
):
    if not body.message or not body.message.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El mensaje no puede estar vacío",
        )

    rol       = payload.get("rol", "operador")
    tenant_id = payload.get("tenant_id", "")
    user_id   = int(payload.get("user_id", 0))
    username  = payload.get("username", "")

    context = AgentContext(
        tenant_id=tenant_id,
        user_id=user_id,
        username=username,
        rol=rol,
    )

    if rol == "admin":
        from backend.agents.orchestrator import handle as orchestrator_handle
        result = await orchestrator_handle(body.message, context, db)
    else:
        agente = _ROL_AGENTE.get(rol)
        if not agente:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"El rol '{rol}' no tiene un agente IA asignado",
            )

        if agente == "financial":
            from backend.agents.financial_agent import handle
        elif agente == "logistics":
            from backend.agents.logistics_agent import handle
        elif agente == "commercial":
            from backend.agents.commercial_agent import handle
        elif agente == "analytics":
            from backend.agents.analytics_agent import handle
        else:
            raise HTTPException(status_code=500, detail="Agente no reconocido")

        result = await handle(body.message, context, db)

    tokens_in  = result.get("tokens_in", 0)
    tokens_out = result.get("tokens_out", 0)
    if tokens_in > 0 or tokens_out > 0:
        background_tasks.add_task(
            _record_consumption_bg,
            tenant_id,
            result.get("agent_used", "unknown"),
            tokens_in,
            tokens_out,
            result.get("costo_usd", 0.0),
        )

    return ok(data={
        "agent_used":    result.get("agent_used"),
        "response":      result.get("response"),
        "data":          result.get("data"),
        "actions_taken": result.get("actions_taken", []),
        "classified_as": result.get("classified_as"),
        "intent":        result.get("intent"),
    })
