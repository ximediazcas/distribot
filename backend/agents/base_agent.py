"""
backend/agents/base_agent.py
Clase base para agentes IA. Template Method pattern.
"""

import logging
import time
from abc import ABC, abstractmethod
from sqlalchemy.orm import Session
from backend.agents.agent_context import AgentContext, call_llm, add_message, get_history
from backend.agents.agent_utils import parse_accion, clean_response

log = logging.getLogger("BaseAgent")


class BaseAgent(ABC):
    """Clase base para agentes IA."""

    async def handle(self, message: str, context: AgentContext, db: Session) -> dict:
        """Implementa el flujo común de todos los agentes."""
        t0 = time.monotonic()
        add_message(context.tenant_id, context.user_id, "user", message)
        ctx_summary = self.build_context_summary(context, db)
        history = get_history(context.tenant_id, context.user_id)

        system = self.get_system_prompt()
        if ctx_summary:
            system += f"\n\nESTADO ACTUAL DEL SISTEMA:\n{ctx_summary}"

        messages = history[:-1] + [{"role": "user", "content": message}]
        llm_response = call_llm(system, messages)
        accion = parse_accion(llm_response)
        clean_resp = clean_response(llm_response)

        data, actions_taken, response_update = await self.process_response(accion, clean_resp, context, db)
        if response_update:
            clean_resp += response_update

        add_message(context.tenant_id, context.user_id, "assistant", clean_resp)

        log.info("agent_handle", extra={
            "event":      "agent_handle",
            "agent":      self.get_agent_name(),
            "tenant_id":  context.tenant_id,
            "user_id":    context.user_id,
            "latency_ms": int((time.monotonic() - t0) * 1000),
            "actions":    len(actions_taken),
        })

        return {
            "agent_used": self.get_agent_name(),
            "response": clean_resp,
            "data": data,
            "actions_taken": actions_taken,
        }

    @abstractmethod
    def get_agent_name(self) -> str:
        pass

    @abstractmethod
    def get_system_prompt(self) -> str:
        pass

    @abstractmethod
    def build_context_summary(self, context: AgentContext, db: Session) -> str:
        pass

    @abstractmethod
    async def process_response(self, accion: dict | None, clean_resp: str, context: AgentContext, db: Session) -> tuple[dict | None, list, str]:
        pass
