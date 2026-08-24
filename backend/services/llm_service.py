"""
backend/services/llm_service.py
Servicio unificado de LLM con soporte para múltiples proveedores.
"""

import os
import logging
import time
from typing import Optional

log = logging.getLogger("DistriBotLLM")

ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
LLM_PRIMARY = os.getenv("LLM_PRIMARY", "anthropic").lower()
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "30.0"))

_anthropic_key = os.getenv("ANTHROPIC_API_KEY", "")
_groq_key = os.getenv("GROQ_API_KEY", "")

_anthropic_client = None
_groq_client = None

if _anthropic_key and not _anthropic_key.endswith("..."):
    try:
        import anthropic as _anthropic_mod
        _anthropic_client = _anthropic_mod.Anthropic(api_key=_anthropic_key)
        log.info("Anthropic client initialized")
    except Exception as e:
        log.warning(f"Failed to initialize Anthropic client: {e}")

if _groq_key:
    try:
        from groq import Groq as _Groq
        _groq_client = _Groq(api_key=_groq_key)
        log.info("Groq client initialized")
    except Exception as e:
        log.warning(f"Failed to initialize Groq client: {e}")


class LLMService:
    """Servicio unificado para llamadas a LLM."""

    @staticmethod
    def call(system_prompt: str, messages: list, max_tokens: int = 1200, preferred_provider: Optional[str] = None) -> str:
        """Llama al LLM con fallback automático."""
        text, _, _ = LLMService._call_with_fallback(system_prompt, messages, max_tokens, preferred_provider)
        return text

    @staticmethod
    def call_with_usage(system_prompt: str, messages: list, max_tokens: int = 1200, preferred_provider: Optional[str] = None) -> tuple[str, int, int]:
        """Llama al LLM y retorna (response, tokens_in, tokens_out)."""
        return LLMService._call_with_fallback(system_prompt, messages, max_tokens, preferred_provider)

    @staticmethod
    def _call_with_fallback(system_prompt: str, messages: list, max_tokens: int, preferred_provider: Optional[str]) -> tuple[str, int, int]:
        primary = preferred_provider or LLM_PRIMARY
        if primary == "anthropic":
            result = LLMService._call_anthropic(system_prompt, messages, max_tokens)
            if result:
                return result
            log.warning("Anthropic failed, falling back to Groq")
            return LLMService._call_groq(system_prompt, messages, max_tokens) or ("Error al llamar LLM", 0, 0)
        else:
            result = LLMService._call_groq(system_prompt, messages, max_tokens)
            if result:
                return result
            log.warning("Groq failed, falling back to Anthropic")
            return LLMService._call_anthropic(system_prompt, messages, max_tokens) or ("Error al llamar LLM", 0, 0)

    @staticmethod
    def _call_anthropic(system_prompt: str, messages: list, max_tokens: int) -> Optional[tuple[str, int, int]]:
        if not _anthropic_client:
            return None
        t0 = time.monotonic()
        try:
            response = _anthropic_client.messages.create(
                model=ANTHROPIC_MODEL,
                max_tokens=max_tokens,
                system=system_prompt,
                messages=messages,
                timeout=LLM_TIMEOUT,
            )
            latency_ms = int((time.monotonic() - t0) * 1000)
            log.info("llm_call", extra={
                "event": "llm_call", "provider": "anthropic",
                "tokens_in": response.usage.input_tokens,
                "tokens_out": response.usage.output_tokens,
                "latency_ms": latency_ms,
            })
            return response.content[0].text, response.usage.input_tokens, response.usage.output_tokens
        except Exception as e:
            log.error("llm_error", extra={"event": "llm_error", "provider": "anthropic",
                                          "latency_ms": int((time.monotonic() - t0) * 1000),
                                          "msg": str(e)})
            return None

    @staticmethod
    def _call_groq(system_prompt: str, messages: list, max_tokens: int) -> Optional[tuple[str, int, int]]:
        if not _groq_client:
            return None
        t0 = time.monotonic()
        try:
            all_msgs = [{"role": "system", "content": system_prompt}] + messages
            response = _groq_client.chat.completions.create(
                model=GROQ_MODEL,
                max_tokens=max_tokens,
                messages=all_msgs,
                timeout=LLM_TIMEOUT,
            )
            usage = response.usage
            tokens_in = usage.prompt_tokens if usage else 0
            tokens_out = usage.completion_tokens if usage else 0
            latency_ms = int((time.monotonic() - t0) * 1000)
            log.info("llm_call", extra={
                "event": "llm_call", "provider": "groq",
                "tokens_in": tokens_in, "tokens_out": tokens_out,
                "latency_ms": latency_ms,
            })
            return response.choices[0].message.content, tokens_in, tokens_out
        except Exception as e:
            log.error("llm_error", extra={"event": "llm_error", "provider": "groq",
                                          "latency_ms": int((time.monotonic() - t0) * 1000),
                                          "msg": str(e)})
            return None

    @staticmethod
    def get_available_providers() -> list[str]:
        providers = []
        if _anthropic_client:
            providers.append("anthropic")
        if _groq_client:
            providers.append("groq")
        return providers

    @staticmethod
    def is_available(provider: str = "any") -> bool:
        available = LLMService.get_available_providers()
        if provider == "any":
            return len(available) > 0
        return provider in available
