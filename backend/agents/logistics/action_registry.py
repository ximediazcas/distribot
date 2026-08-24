"""
backend/agents/logistics/action_registry.py
Implementación de Strategy Pattern para las acciones del AgenteLogístico.
"""

import logging
from abc import ABC, abstractmethod
from typing import Type, Dict, Callable
from sqlalchemy.orm import Session

from backend.agents.agent_context import AgentContext
from backend.core.exceptions import ValidationError, DatabaseError, DistriBotError

log = logging.getLogger(__name__)


class ActionHandler(ABC):
    """Clase base para todos los handlers de acciones del agente logístico."""

    @abstractmethod
    def execute(self, accion: dict, context: AgentContext, db: Session) -> dict:
        """
        Ejecuta la acción.

        Returns:
            dict con estructura:
            {
                "ok": bool,
                "error": str (si ok=False),
                ... otros campos según tipo de acción
            }
        """
        pass


class ActionRegistry:
    """Registro singleton de handlers de acciones."""

    _handlers: Dict[str, Type[ActionHandler]] = {}

    @classmethod
    def register(cls, action_type: str) -> Callable:
        """Decorador para registrar un handler por tipo de acción."""
        def decorator(handler_class: Type[ActionHandler]) -> Type[ActionHandler]:
            cls._handlers[action_type] = handler_class
            return handler_class
        return decorator

    @classmethod
    def get_handler(cls, action_type: str) -> ActionHandler | None:
        """Obtiene una instancia del handler para un tipo de acción."""
        handler_class = cls._handlers.get(action_type)
        if handler_class:
            return handler_class()
        return None

    @classmethod
    def list_handlers(cls) -> list[str]:
        """Lista todos los tipos de acción registrados."""
        return list(cls._handlers.keys())

    @classmethod
    def execute_safe(
        cls, action_type: str, accion: dict, context, db: Session
    ) -> dict:
        """
        Ejecuta un handler capturando excepciones y convirtiéndolas a estructura de error.

        Returns:
            dict con "ok" y "error" si hay excepción, o resultado del handler si tuvo éxito
        """
        handler = cls.get_handler(action_type)
        if not handler:
            return {
                "ok": False,
                "error": f"Tipo de acción no soportado: {action_type}",
                "tipo": "unknown_action",
            }

        try:
            return handler.execute(accion, context, db)
        except ValidationError as e:
            return {
                "ok": False,
                "error": str(e),
                "tipo": "validacion",
            }
        except DatabaseError as e:
            log.error(f"DatabaseError en {action_type}: {str(e)}", exc_info=True)
            return {
                "ok": False,
                "error": "Error interno del sistema. Contacte al administrador.",
                "tipo": "sistema",
            }
        except DistriBotError as e:
            return {
                "ok": False,
                "error": str(e),
                "tipo": "aplicacion",
            }
        except Exception as e:
            log.error(f"Excepción no capturada en {action_type}: {str(e)}", exc_info=True)
            return {
                "ok": False,
                "error": "Error inesperado. Contacte al administrador.",
                "tipo": "sistema",
            }
