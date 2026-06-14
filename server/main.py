from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from server.config import settings
from server.llm import LLMProvider, get_llm_provider


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, description="User message to send to the LLM")


class ChatResponse(BaseModel):
    response: str


llm: LLMProvider | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global llm
    llm = get_llm_provider()
    yield


app = FastAPI(
    title="Remote LLM Server",
    description="Server-side LLM API for remote clients",
    lifespan=lifespan,
)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "provider": settings.llm_provider}


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    if llm is None:
        raise HTTPException(status_code=503, detail="LLM provider not initialized")

    try:
        response_text = await llm.generate(request.message)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"LLM request failed: {exc}") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return ChatResponse(response=response_text)
