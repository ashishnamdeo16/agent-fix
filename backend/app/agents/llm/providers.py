"""Provider-backed LLM clients via LangChain chat models.

A single ``LangChainLLMClient`` wraps any LangChain chat model; ``build_chat_model``
constructs the right one for the configured provider (Gemini / OpenAI / Anthropic
/ OpenRouter). Imports are lazy so the app runs without every provider SDK
installed and offline (the stub client covers the no-key case).
"""

from __future__ import annotations

from typing import Any

from app.agents.llm.base import LLMResponse
from app.agents.llm.pricing import estimate_cost
from app.core.config import ProviderName, Settings
from app.schemas.enums import AgentRole


def build_chat_model(
    provider: ProviderName, model: str, settings: Settings, *, temperature: float
) -> Any:
    api_key = settings.api_key_for_provider(provider)
    timeout = settings.llm_timeout_seconds

    if provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model=model, google_api_key=api_key, temperature=temperature, timeout=timeout
        )
    if provider == "openai":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=model, api_key=api_key, temperature=temperature, timeout=timeout
        )
    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(
            model=model, api_key=api_key, temperature=temperature, timeout=timeout
        )
    if provider == "openrouter":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=model,
            api_key=api_key,
            base_url="https://openrouter.ai/api/v1",
            temperature=temperature,
            timeout=timeout,
        )
    raise ValueError(f"Unknown provider: {provider}")


class LangChainLLMClient:
    """Adapts a LangChain chat model to the ``LLMClient`` protocol."""

    def __init__(self, *, provider: ProviderName, model: str, settings: Settings) -> None:
        self.provider = provider
        self.model = model
        self._settings = settings

    async def complete(
        self,
        *,
        system: str,
        prompt: str,
        role: AgentRole,
        temperature: float = 0.1,
    ) -> LLMResponse:
        from langchain_core.messages import HumanMessage, SystemMessage

        chat = build_chat_model(
            self.provider, self.model, self._settings, temperature=temperature
        )
        messages = [SystemMessage(content=system), HumanMessage(content=prompt)]
        result = await chat.ainvoke(messages)

        text = result.content if isinstance(result.content, str) else str(result.content)
        tokens_in, tokens_out = _extract_usage(result)
        cost = estimate_cost(self.model, tokens_in, tokens_out)
        return LLMResponse(
            text=text,
            model=self.model,
            provider=self.provider,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=cost,
        )


def _extract_usage(result: Any) -> tuple[int, int]:
    usage = getattr(result, "usage_metadata", None)
    if isinstance(usage, dict):
        return int(usage.get("input_tokens", 0)), int(usage.get("output_tokens", 0))
    meta = getattr(result, "response_metadata", {}) or {}
    token_usage = meta.get("token_usage") or meta.get("usage") or {}
    return (
        int(token_usage.get("prompt_tokens", 0) or token_usage.get("input_tokens", 0)),
        int(token_usage.get("completion_tokens", 0) or token_usage.get("output_tokens", 0)),
    )
