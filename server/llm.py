from server.config import settings
from server.providers.base import LLMProvider
from server.providers.ollama import OllamaProvider
from server.providers.openai import OpenAIProvider

PROVIDERS: dict[str, type[LLMProvider]] = {
    "ollama": OllamaProvider,
    "openai": OpenAIProvider,
}


def get_llm_provider() -> LLMProvider:
    provider_cls = PROVIDERS.get(settings.llm_provider)
    if provider_cls is None:
        supported = ", ".join(sorted(PROVIDERS))
        raise ValueError(
            f"Unsupported LLM provider: {settings.llm_provider!r}. Supported: {supported}"
        )
    return provider_cls()
