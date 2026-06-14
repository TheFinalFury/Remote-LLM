import json
from collections.abc import AsyncIterator

import httpx

from server.config import settings
from server.exceptions import LLMNotReadyError, LLMResponseError
from server.providers.base import LLMProvider


class OllamaProvider(LLMProvider):
    def __init__(self) -> None:
        super().__init__()
        self.base_url = settings.ollama_base_url.rstrip("/")
        self.model = settings.ollama_model
        self.keep_alive = settings.ollama_keep_alive

    def _payload(self, messages: list[dict[str, str]], *, stream: bool) -> dict:
        return {
            "model": self.model,
            "messages": messages,
            "stream": stream,
            "keep_alive": self.keep_alive,
        }

    async def check_ready(self) -> None:
        try:
            response = await self.client.get(f"{self.base_url}/api/tags")
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise self.wrap_http_error(exc, provider="Ollama") from exc

    async def generate(self, messages: list[dict[str, str]]) -> str:
        try:
            response = await self.client.post(
                f"{self.base_url}/api/chat",
                json=self._payload(messages, stream=False),
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise self.wrap_http_error(exc, provider="Ollama") from exc

        try:
            data = response.json()
            content = data["message"]["content"]
        except (KeyError, TypeError, json.JSONDecodeError) as exc:
            raise LLMResponseError("Ollama returned an unexpected response shape") from exc

        return self.extract_text(content, provider="Ollama")

    async def generate_stream(self, messages: list[dict[str, str]]) -> AsyncIterator[str]:
        try:
            async with self.client.stream(
                "POST",
                f"{self.base_url}/api/chat",
                json=self._payload(messages, stream=True),
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    chunk = data.get("message", {}).get("content")
                    if chunk:
                        yield chunk
        except httpx.HTTPError as exc:
            raise LLMNotReadyError(f"Ollama streaming request failed: {exc}") from exc
