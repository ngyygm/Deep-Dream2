"""Async LLM client — OpenAI/Ollama/GLM compatible."""

from __future__ import annotations

import json
from typing import Any, Optional

import structlog
from openai import AsyncOpenAI

logger = structlog.get_logger()


class LLMClient:
    """Async LLM client wrapping OpenAI SDK (works with Ollama/GLM too)."""

    def __init__(self, cfg: dict[str, Any]):
        llm_cfg = cfg.get("llm", {})
        self.model = llm_cfg.get("model", "gpt-4")
        self.max_tokens = llm_cfg.get("max_tokens", 4096)
        self.temperature = llm_cfg.get("temperature", 0.3)

        api_key = llm_cfg.get("api_key") or "sk-placeholder"
        base_url = llm_cfg.get("base_url")

        self.client = AsyncOpenAI(
            api_key=api_key,
            base_url=base_url,
        )

    async def chat(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        json_mode: bool = False,
        **kwargs,
    ) -> str:
        """Send a chat completion request and return the text response."""
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        response = await self.client.chat.completions.create(
            model=kwargs.get("model", self.model),
            messages=messages,
            max_tokens=kwargs.get("max_tokens", self.max_tokens),
            temperature=kwargs.get("temperature", self.temperature),
            response_format={"type": "json_object"} if json_mode else None,
        )

        content = response.choices[0].message.content or ""

        # Log usage
        if response.usage:
            logger.info(
                "llm.chat",
                model=self.model,
                prompt_tokens=response.usage.prompt_tokens,
                completion_tokens=response.usage.completion_tokens,
            )

        return content

    async def chat_json(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
    ) -> dict:
        """Send a chat request expecting JSON response."""
        text = await self.chat(prompt, system_prompt, json_mode=True)
        return json.loads(text)

    async def embed(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for a list of texts."""
        response = await self.client.embeddings.create(
            model=self.model,
            input=texts,
        )
        return [item.embedding for item in response.data]
