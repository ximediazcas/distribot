"""
backend/agents/context_store.py
Abstracción para almacenamiento de contexto de conversación.
Interfaz para soportar múltiples backends (memoria, Redis, etc).
"""

from abc import ABC, abstractmethod
from typing import Optional
import time
import threading


class ContextStore(ABC):
    """Interfaz abstracta para almacenamiento de contexto de sesión."""

    # ─── Historial de conversación ───────────────────────────────────────────

    @abstractmethod
    def add_message(self, tenant_id: str, user_id: int, role: str, content: str) -> None:
        """Agrega un mensaje al historial de la sesión."""
        pass

    @abstractmethod
    def get_history(self, tenant_id: str, user_id: int) -> list:
        """Retorna el historial de conversación completo."""
        pass

    @abstractmethod
    def clear_history(self, tenant_id: str, user_id: int) -> None:
        """Limpia el historial de la sesión."""
        pass

    # ─── Acciones pendientes de confirmación ─────────────────────────────────

    @abstractmethod
    def set_pending_action(self, tenant_id: str, user_id: int, action: dict) -> None:
        """Guarda una acción pendiente de confirmación."""
        pass

    @abstractmethod
    def get_pending_action(self, tenant_id: str, user_id: int) -> Optional[dict]:
        """Retorna la acción pendiente (None si expiró)."""
        pass

    @abstractmethod
    def clear_pending_action(self, tenant_id: str, user_id: int) -> None:
        """Limpia la acción pendiente."""
        pass

    # ─── Último agente usado ────────────────────────────────────────────────

    @abstractmethod
    def set_last_agent(self, tenant_id: str, user_id: int, agent: str) -> None:
        """Registra el último agente usado en la sesión."""
        pass

    @abstractmethod
    def get_last_agent(self, tenant_id: str, user_id: int) -> Optional[str]:
        """Retorna el nombre del último agente usado."""
        pass

    # ─── Cache de contexto IA (TTL 5 min) ────────────────────────────────────

    @abstractmethod
    def set_ai_context(self, tenant_id: str, context: str) -> None:
        """Cachea el contexto de inventario de IA con TTL 5 min."""
        pass

    @abstractmethod
    def get_ai_context(self, tenant_id: str) -> Optional[str]:
        """Retorna el contexto IA cacheado (None si expiró)."""
        pass

    @abstractmethod
    def invalidate_ai_context(self, tenant_id: str) -> None:
        """Invalida el cache de contexto IA."""
        pass


class InMemoryContextStore(ContextStore):
    """Implementación en memoria del ContextStore (estado actual)."""

    _MAX_TURNS = 20
    _PENDING_TTL_SECONDS = 1800  # 30 min
    _AI_CONTEXT_TTL_SECONDS = 300  # 5 min
    _CLEANUP_INTERVAL_SECONDS = 300  # cada 5 min
    _INACTIVITY_TIMEOUT_SECONDS = 3600  # 1 hora sin actividad

    def __init__(self):
        self._history: dict[str, list] = {}
        self._history_lock = threading.Lock()

        self._pending_actions: dict[str, dict] = {}
        self._pending_lock = threading.Lock()

        self._last_agent: dict[str, str] = {}
        self._last_agent_lock = threading.Lock()

        self._ai_context: dict[str, dict] = {}
        self._ai_context_lock = threading.Lock()

        self._last_activity: dict[str, float] = {}
        self._activity_lock = threading.Lock()

        self._cleanup_timer: Optional[threading.Timer] = None
        self._start_cleanup()

    def add_message(self, tenant_id: str, user_id: int, role: str, content: str) -> None:
        key = f"{tenant_id}:{user_id}"
        self._update_activity(key)
        with self._history_lock:
            if key not in self._history:
                self._history[key] = []
            self._history[key].append({"role": role, "content": content})
            if len(self._history[key]) > self._MAX_TURNS:
                self._history[key] = self._history[key][-self._MAX_TURNS:]

    def get_history(self, tenant_id: str, user_id: int) -> list:
        key = f"{tenant_id}:{user_id}"
        with self._history_lock:
            return list(self._history.get(key, []))

    def clear_history(self, tenant_id: str, user_id: int) -> None:
        key = f"{tenant_id}:{user_id}"
        self._update_activity(key)
        with self._history_lock:
            self._history.pop(key, None)

    def set_pending_action(self, tenant_id: str, user_id: int, action: dict) -> None:
        key = f"{tenant_id}:{user_id}"
        self._update_activity(key)
        with self._pending_lock:
            self._pending_actions[key] = {
                "action": action,
                "expires": time.time() + self._PENDING_TTL_SECONDS,
            }

    def get_pending_action(self, tenant_id: str, user_id: int) -> Optional[dict]:
        key = f"{tenant_id}:{user_id}"
        self._update_activity(key)
        with self._pending_lock:
            entry = self._pending_actions.get(key)
            if entry and entry["expires"] < time.time():
                self._pending_actions.pop(key, None)
                return None
            return entry["action"] if entry else None

    def clear_pending_action(self, tenant_id: str, user_id: int) -> None:
        key = f"{tenant_id}:{user_id}"
        self._update_activity(key)
        with self._pending_lock:
            self._pending_actions.pop(key, None)

    def set_last_agent(self, tenant_id: str, user_id: int, agent: str) -> None:
        key = f"{tenant_id}:{user_id}"
        self._update_activity(key)
        with self._last_agent_lock:
            self._last_agent[key] = agent

    def get_last_agent(self, tenant_id: str, user_id: int) -> Optional[str]:
        key = f"{tenant_id}:{user_id}"
        self._update_activity(key)
        with self._last_agent_lock:
            return self._last_agent.get(key)

    def set_ai_context(self, tenant_id: str, context: str) -> None:
        with self._ai_context_lock:
            self._ai_context[tenant_id] = {
                "context": context,
                "expires": time.time() + self._AI_CONTEXT_TTL_SECONDS,
            }

    def get_ai_context(self, tenant_id: str) -> Optional[str]:
        with self._ai_context_lock:
            entry = self._ai_context.get(tenant_id)
            if entry and entry["expires"] < time.time():
                self._ai_context.pop(tenant_id, None)
                return None
            return entry["context"] if entry else None

    def invalidate_ai_context(self, tenant_id: str) -> None:
        with self._ai_context_lock:
            self._ai_context.pop(tenant_id, None)

    # ─── Limpieza automática de sesiones inactivas ───────────────────────────

    def _update_activity(self, key: str) -> None:
        """Actualiza timestamp de última actividad para una sesión."""
        with self._activity_lock:
            self._last_activity[key] = time.time()

    def _start_cleanup(self) -> None:
        """Inicia el timer de cleanup periódico."""
        def _cleanup():
            now = time.time()
            cutoff = now - self._INACTIVITY_TIMEOUT_SECONDS
            stale_keys = []

            with self._activity_lock:
                stale_keys = [k for k, last_t in self._last_activity.items() if last_t < cutoff]

            if stale_keys:
                with self._history_lock:
                    for k in stale_keys:
                        self._history.pop(k, None)

                with self._last_agent_lock:
                    for k in stale_keys:
                        self._last_agent.pop(k, None)

                with self._pending_lock:
                    for k in stale_keys:
                        self._pending_actions.pop(k, None)

                with self._activity_lock:
                    for k in stale_keys:
                        self._last_activity.pop(k, None)

            self._cleanup_timer = threading.Timer(self._CLEANUP_INTERVAL_SECONDS, _cleanup)
            self._cleanup_timer.daemon = True
            self._cleanup_timer.start()

        self._cleanup_timer = threading.Timer(self._CLEANUP_INTERVAL_SECONDS, _cleanup)
        self._cleanup_timer.daemon = True
        self._cleanup_timer.start()
