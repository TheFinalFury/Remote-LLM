from typing import Literal

from pydantic import BaseModel, Field, model_validator

from server.config import settings


class Message(BaseModel):
    role: Literal["user", "assistant", "system"]
    content: str = Field(..., min_length=1, max_length=settings.max_message_length)


class ChatRequest(BaseModel):
    message: str | None = Field(
        default=None,
        min_length=1,
        max_length=settings.max_message_length,
        description="Single user message (legacy)",
    )
    messages: list[Message] | None = Field(
        default=None,
        min_length=1,
        description="Full conversation history",
    )

    @model_validator(mode="after")
    def require_message_or_messages(self) -> "ChatRequest":
        if not self.message and not self.messages:
            raise ValueError("Either 'message' or 'messages' must be provided")
        return self

    def resolve_messages(self) -> list[dict[str, str]]:
        if self.messages:
            return [message.model_dump() for message in self.messages]
        assert self.message is not None
        return [{"role": "user", "content": self.message}]


class ChatResponse(BaseModel):
    response: str


class HealthResponse(BaseModel):
    status: str
    provider: str


class ReadyResponse(BaseModel):
    status: str
    provider: str
    backend: str
