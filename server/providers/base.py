from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

import httpx

from server.config import settings
from server.exceptions import LLMNotReadyError, LLMResponseError


class LLMProvider(ABC):
    def __init__(self) -> None:
        self._client: httpx.AsyncClient | None = None
        self._timeout = settings.llm_timeout_seconds

    async def startup(self) -> None:
        self._client = httpx.AsyncClient(timeout=self._timeout)

    async def shutdown(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None:
            raise RuntimeError("LLM provider client is not initialized")
        return self._client

    @abstractmethod
    async def generate(self, messages: list[dict[str, str]]) -> str:
        pass

    async def generate_stream(self, messages: list[dict[str, str]]) -> AsyncIterator[str]:
        response = await self.generate(messages)
        yield response

    @abstractmethod
    async def check_ready(self) -> None:
        pass

    @staticmethod
    def extract_text(content: str | None, *, provider: str) -> str:
        if content is None or not content.strip():
            raise LLMResponseError(f"{provider} returned empty content")
        return content

    @staticmethod
    def wrap_http_error(exc: httpx.HTTPError, *, provider: str) -> LLMNotReadyError:
        return LLMNotReadyError(f"{provider} request failed: {exc}")
