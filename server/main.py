import json
import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from server.auth import verify_api_key
from server.config import settings
from server.exceptions import LLMNotReadyError, LLMResponseError
from server.llm import get_llm_provider
from server.providers.base import LLMProvider
from server.rate_limit import enforce_rate_limit
from server.schemas import ChatRequest, ChatResponse, HealthResponse, ReadyResponse

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        provider = get_llm_provider()
    except ValueError as exc:
        logger.error("Failed to initialize LLM provider: %s", exc)
        raise SystemExit(1) from exc

    await provider.startup()
    app.state.llm = provider
    logger.info("LLM provider ready: %s", settings.llm_provider)

    try:
        yield
    finally:
        await provider.shutdown()
        logger.info("LLM provider shut down")


app = FastAPI(
    title="Remote LLM Server",
    description="Server-side LLM API for remote clients",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_llm(request: Request) -> LLMProvider:
    llm = getattr(request.app.state, "llm", None)
    if llm is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="LLM provider not initialized")
    return llm


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok", provider=settings.llm_provider)


@app.get("/health/ready", response_model=ReadyResponse)
async def health_ready(llm: LLMProvider = Depends(get_llm)) -> ReadyResponse:
    try:
        await llm.check_ready()
    except LLMNotReadyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    return ReadyResponse(status="ok", provider=settings.llm_provider, backend="reachable")


@app.post("/chat", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    llm: LLMProvider = Depends(get_llm),
    _: None = Depends(verify_api_key),
    __: None = Depends(enforce_rate_limit),
) -> ChatResponse:
    messages = body.resolve_messages()
    started = time.perf_counter()

    try:
        response_text = await llm.generate(messages)
    except LLMNotReadyError as exc:
        logger.warning("LLM backend error: %s", exc)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    except LLMResponseError as exc:
        logger.warning("LLM response error: %s", exc)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    except httpx.HTTPError as exc:
        logger.warning("Unexpected HTTP error from LLM backend: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="LLM request failed",
        ) from exc
    except Exception:
        logger.exception("Unexpected error while generating response")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred",
        )

    elapsed_ms = (time.perf_counter() - started) * 1000
    logger.info(
        "Chat completed provider=%s messages=%d latency_ms=%.1f",
        settings.llm_provider,
        len(messages),
        elapsed_ms,
    )
    return ChatResponse(response=response_text)


@app.post("/chat/stream")
async def chat_stream(
    body: ChatRequest,
    llm: LLMProvider = Depends(get_llm),
    _: None = Depends(verify_api_key),
    __: None = Depends(enforce_rate_limit),
) -> StreamingResponse:
    messages = body.resolve_messages()
    started = time.perf_counter()

    async def event_generator() -> AsyncIterator[str]:
        try:
            async for chunk in llm.generate_stream(messages):
                yield f"data: {json.dumps({'content': chunk})}\n\n"
            yield "data: [DONE]\n\n"
            elapsed_ms = (time.perf_counter() - started) * 1000
            logger.info(
                "Chat stream completed provider=%s messages=%d latency_ms=%.1f",
                settings.llm_provider,
                len(messages),
                elapsed_ms,
            )
        except LLMNotReadyError as exc:
            logger.warning("LLM backend streaming error: %s", exc)
            yield f"data: {json.dumps({'error': str(exc)})}\n\n"
        except LLMResponseError as exc:
            logger.warning("LLM response streaming error: %s", exc)
            yield f"data: {json.dumps({'error': str(exc)})}\n\n"
        except Exception:
            logger.exception("Unexpected streaming error")
            yield f"data: {json.dumps({'error': 'An unexpected error occurred'})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")
