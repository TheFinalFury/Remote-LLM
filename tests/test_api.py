import pytest
from fastapi.testclient import TestClient

from server.config import settings
from server.exceptions import LLMResponseError
from server.providers.base import LLMProvider


def test_extract_text_rejects_empty():
    with pytest.raises(LLMResponseError):
        LLMProvider.extract_text(None, provider="test")
    with pytest.raises(LLMResponseError):
        LLMProvider.extract_text("   ", provider="test")


def test_extract_text_accepts_content():
    assert LLMProvider.extract_text("hello", provider="test") == "hello"


def test_auth_required_when_api_key_set(app_with_mock, monkeypatch):
    monkeypatch.setattr(settings, "api_key", "secret-key")
    client = TestClient(app_with_mock)

    unauthorized = client.post("/chat", json={"message": "Hello"})
    assert unauthorized.status_code == 401

    authorized = client.post(
        "/chat",
        json={"message": "Hello"},
        headers={"X-API-Key": "secret-key"},
    )
    assert authorized.status_code == 200

    monkeypatch.setattr(settings, "api_key", "")


def test_chat_stream(app_with_mock):
    client = TestClient(app_with_mock)
    with client.stream("POST", "/chat/stream", json={"message": "Hello"}) as response:
        assert response.status_code == 200
        body = "".join(response.iter_lines())
        assert "mock" in body
        assert "reply" in body
