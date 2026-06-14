import pytest

from server.schemas import ChatRequest


def test_resolve_single_message():
    request = ChatRequest(message="Hello")
    assert request.resolve_messages() == [{"role": "user", "content": "Hello"}]


def test_resolve_messages_list():
    request = ChatRequest(
        messages=[
            {"role": "system", "content": "Be concise."},
            {"role": "user", "content": "Hi"},
        ]
    )
    assert len(request.resolve_messages()) == 2


def test_requires_message_or_messages():
    with pytest.raises(ValueError):
        ChatRequest()
