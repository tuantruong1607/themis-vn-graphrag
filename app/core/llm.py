"""LLM client wrapper for structured extraction and generation."""

from __future__ import annotations

import json
import logging
from typing import Any

from app.config import Settings, get_settings
from app.utils.vietnamese import fix_unicode_escapes

logger = logging.getLogger("app.core.llm")


class LLMClient:
    """Wrapper for calling LLMs (OpenAI by default) with temperature, timeout and structured JSON output."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._client: Any = None

    def _get_client(self) -> Any:
        if self._client is None:
            from openai import OpenAI

            api_key = (
                self.settings.llm_api_key.get_secret_value()
                if self.settings.llm_api_key
                else None
            )

            if not api_key:
                raise ValueError("LLM API key is required. Set LLM_API_KEY in .env")

            self._client = OpenAI(
                api_key=api_key,
                timeout=self.settings.model_timeout_seconds,
            )
        return self._client

    def generate(
        self,
        prompt: str,
        system_prompt: str = "",
        temperature: float = 0.0,
        response_format: dict[str, Any] | None = None,
        seed: int | None = 0,
    ) -> str:
        """Call LLM and return completion text."""
        client = self._get_client()
        model = self.settings.llm_model or "gpt-4o-mini"

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        kwargs: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
        }
        if seed is not None:
            kwargs["seed"] = seed
        if response_format:
            kwargs["response_format"] = response_format

        response = client.chat.completions.create(**kwargs)
        content = response.choices[0].message.content or ""
        return fix_unicode_escapes(content)

    def extract_structured(
        self,
        prompt: str,
        system_prompt: str = "",
        json_schema: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Extract structured JSON matching a schema or generic JSON object."""
        response_format = {"type": "json_object"}
        raw_text = self.generate(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=0.0,
            response_format=response_format,
        )
        try:
            return json.loads(raw_text)
        except json.JSONDecodeError as exc:
            logger.error("Failed to parse JSON response: %s\nRaw output: %s", exc, raw_text)
            return {}
