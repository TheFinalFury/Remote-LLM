class LLMResponseError(Exception):
    """Raised when an LLM backend returns an unexpected or malformed response."""


class LLMNotReadyError(Exception):
    """Raised when the LLM backend is unreachable or not ready."""
