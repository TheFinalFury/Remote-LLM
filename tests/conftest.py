from collections.abc import AsyncIterator

import pytest

from server.exceptions import LLMNotReadyError, LLMResponseError
from server.providers.base import LLMProvider


class MockLLMProvider(LLMProvider):
    def __init__(self, *, ready: bool = True, response: str = "mock reply") -> None:
        super().__init__()
        self.ready = ready
        self.response = response
        self.last_messages: list[dict[str, str]] | None = None

    async def generate(self, messages: list[dict[str, str]]) -> str:
        self.last_messages = messages
        if not self.ready:
            raise LLMNotReadyError("backend unavailable")
        return self.response

    async def generate_stream(self, messages: list[dict[str, str]]) -> AsyncIterator[str]:
        self.last_messages = messages
        if not self.ready:
            raise LLMNotReadyError("backend unavailable")
        for part in self.response.split():
            yield part + " "

    async def check_ready(self) -> None:
        if not self.ready:
            raise LLMNotReadyError("backend unavailable")


@pytest.fixture
def mock_provider() -> MockLLMProvider:
    return MockLLMProvider()


@pytest.fixture
def app_with_mock(mock_provider: MockLLMProvider, monkeypatch):
    monkeypatch.setattr("server.main.get_llm_provider", lambda: mock_provider)
    from server.main import app

    app.state.llm = mock_provider
    return app
