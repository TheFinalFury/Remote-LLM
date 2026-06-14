import json
from collections.abc import AsyncIterator

import httpx

from server.config import settings
from server.exceptions import LLMNotReadyError, LLMResponseError
from server.providers.base import LLMProvider


class OpenAIProvider(LLMProvider):
    def __init__(self) -> None:
        super().__init__()
        if not settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY is required when LLM_PROVIDER=openai")
        self.base_url = settings.openai_base_url.rstrip("/")
        self.model = settings.openai_model
        self.api_key = settings.openai_api_key

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}"}

    def _payload(self, messages: list[dict[str, str]], *, stream: bool) -> dict:
        return {
            "model": self.model,
            "messages": messages,
            "stream": stream,
        }

    async def check_ready(self) -> None:
        try:
            response = await self.client.get(
                f"{self.base_url}/models",
                headers=self._headers(),
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise self.wrap_http_error(exc, provider="OpenAI-compatible API") from exc

    async def generate(self, messages: list[dict[str, str]]) -> str:
        try:
            response = await self.client.post(
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=self._payload(messages, stream=False),
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise self.wrap_http_error(exc, provider="OpenAI-compatible API") from exc

        try:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
        except (KeyError, TypeError, IndexError, json.JSONDecodeError) as exc:
            raise LLMResponseError(
                "OpenAI-compatible API returned an unexpected response shape"
            ) from exc

        return self.extract_text(content, provider="OpenAI-compatible API")

    async def generate_stream(self, messages: list[dict[str, str]]) -> AsyncIterator[str]:
        try:
            async with self.client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=self._payload(messages, stream=True),
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    payload = line.removeprefix("data: ").strip()
                    if payload == "[DONE]":
                        break
                    try:
                        data = json.loads(payload)
                        chunk = data["choices"][0]["delta"].get("content")
                    except (KeyError, TypeError, IndexError, json.JSONDecodeError):
                        continue
                    if chunk:
                        yield chunk
        except httpx.HTTPError as exc:
            raise LLMNotReadyError(
                f"OpenAI-compatible API streaming request failed: {exc}"
            ) from exc
