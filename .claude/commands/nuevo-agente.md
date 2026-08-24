Crea el scaffold de un nuevo agente IA en `backend/agents/`.

El nombre del agente es: $ARGUMENTS

Genera el archivo `backend/agents/{nombre}_agent.py` con esta estructura base:

```python
from sqlalchemy.orm import Session
from backend.agents.agent_context import AgentContext


async def handle(message: str, context: AgentContext, db: Session) -> dict:
    """
    Agente {Nombre}.
    Solo responde consultas de su dominio. Nunca escribe en DB salvo que sea explícito.
    """
    # TODO: implementar lógica del agente
    return {
        "agent_used": "{nombre}",
        "response": "",
        "data": None,
        "actions_taken": []
    }
```

Luego indica al usuario que debe registrar el agente en `backend/routers/agents.py` dentro del mapa de roles.
