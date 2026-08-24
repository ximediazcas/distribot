# Convenciones de Agentes IA

## Firma estándar

Todos los agentes implementan:
```python
async def handle(message: str, context: AgentContext, db: Session) -> dict:
```

Retorno obligatorio:
```python
{
    "agent_used": str,       # nombre del agente
    "response": str,         # respuesta en lenguaje natural (español)
    "data": dict | None,     # datos estructurados opcionales
    "actions_taken": list    # acciones ejecutadas (inserts, updates)
}
```

## Reglas por agente

| Agente | Escribe en DB | Rol exclusivo |
|--------|--------------|---------------|
| Orquestador | No | admin |
| AgenteComercial | Sí (pedidos_venta) | ventas |
| AgenteFinanciero | Sí (facturas, pagos) | finanzas |
| AgenteLogístico | Sí (ordenes_compra) | logistica |
| AgenteAnalítico | **Nunca** | gerencia |

## System prompts

- Idioma: español peruano.
- Tono: profesional pero cercano, directo.
- Siempre validar antes de escribir (stock disponible, RUC 11 dígitos, montos > 0).
- Nunca inventar datos. Si no hay información, decirlo claramente.

## Modelo IA

- Primario: Claude Haiku 4.5 (`claude-haiku-4-5-20251001`) via `backend/services/llm_service.py`. Override con la env var `ANTHROPIC_MODEL`.
- Fallback: Groq `llama-3.3-70b-versatile` (automático si falla Anthropic).
- No llamar a los SDK de Anthropic ni Groq directamente desde los agentes; usar `llm_service`.

## Contexto de conversación

`AgentContext` mantiene el historial por `{tenant_id}:{user_id}` en memoria.
Usar `context.add_message()` y `context.get_history()` para mantener coherencia entre turnos.
