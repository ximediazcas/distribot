"""
backend/agents/agent_context.py
Contexto compartido entre agentes: historial de conversación en memoria
y helper para llamadas al LLM sin contexto de inventario.
"""

import logging
from dataclasses import dataclass
from backend.services.llm_service import LLMService
from backend.agents.context_store import InMemoryContextStore

log = logging.getLogger("DistriBotAgents")


def call_llm(system_prompt: str, messages: list, max_tokens: int = 1200) -> str:
    """Llama al LLM usando LLMService con fallback automático."""
    result = LLMService.call(system_prompt, messages, max_tokens)
    if not result:
        available = LLMService.get_available_providers()
        if not available:
            return "Error: No hay API key configurada. Agrega ANTHROPIC_API_KEY o GROQ_API_KEY en tu .env"
        return f"Error al llamar al servicio de IA. Proveedores disponibles: {', '.join(available)}"
    return result


# ─── Contexto por sesión ───────────────────────────────────────────────────────

@dataclass
class AgentContext:
    tenant_id: str
    user_id:   int
    username:  str
    rol:       str
    session_id: str = ""


# ─── Singleton global de ContextStore ──────────────────────────────────────────

_store = InMemoryContextStore()


def get_context_store() -> InMemoryContextStore:
    """Retorna el singleton global. En tests: reemplazar con `agent_context._store = InMemoryContextStore()`."""
    return _store


def add_message(tenant_id: str, user_id: int, role: str, content: str) -> None:
    """Agrega un mensaje al historial de la sesión."""
    _store.add_message(tenant_id, user_id, role, content)


def get_history(tenant_id: str, user_id: int) -> list:
    """Retorna el historial de conversación completo."""
    return _store.get_history(tenant_id, user_id)


def clear_history(tenant_id: str, user_id: int) -> None:
    """Limpia el historial de la sesión."""
    _store.clear_history(tenant_id, user_id)


def set_pending_action(tenant_id: str, user_id: int, action: dict) -> None:
    """Guarda una acción pendiente de confirmación."""
    _store.set_pending_action(tenant_id, user_id, action)


def get_pending_action(tenant_id: str, user_id: int) -> dict | None:
    """Retorna la acción pendiente (None si expiró)."""
    return _store.get_pending_action(tenant_id, user_id)


def clear_pending_action(tenant_id: str, user_id: int) -> None:
    """Limpia la acción pendiente."""
    _store.clear_pending_action(tenant_id, user_id)


def set_last_agent(tenant_id: str, user_id: int, agent: str) -> None:
    """Registra el último agente usado en la sesión."""
    _store.set_last_agent(tenant_id, user_id, agent)


def get_last_agent(tenant_id: str, user_id: int) -> str | None:
    """Retorna el nombre del último agente usado."""
    return _store.get_last_agent(tenant_id, user_id)


def set_ai_context(tenant_id: str, context: str) -> None:
    """Cachea el contexto de inventario de IA (TTL 5 min)."""
    _store.set_ai_context(tenant_id, context)


def get_ai_context(tenant_id: str) -> str | None:
    """Retorna el contexto IA cacheado (None si expiró o no existe)."""
    return _store.get_ai_context(tenant_id)


def invalidate_ai_context(tenant_id: str) -> None:
    """Invalida el cache de contexto IA para una refrescada en próximo mensaje."""
    _store.invalidate_ai_context(tenant_id)
