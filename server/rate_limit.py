import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from server.config import settings


class RateLimiter:
    def __init__(self, limit: str) -> None:
        count_text, _, period = limit.partition("/")
        self.max_requests = int(count_text)
        period = period.strip().lower()
        windows = {"second": 1, "minute": 60, "hour": 3600, "day": 86400}
        if period not in windows:
            raise ValueError(f"Unsupported rate limit period: {period!r}")
        self.window_seconds = windows[period]
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> None:
        now = time.monotonic()
        window_start = now - self.window_seconds
        hits = self._hits[key]
        while hits and hits[0] < window_start:
            hits.popleft()
        if len(hits) >= self.max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded",
            )
        hits.append(now)


rate_limiter = RateLimiter(settings.rate_limit)


async def enforce_rate_limit(request: Request) -> None:
    client_host = request.client.host if request.client else "unknown"
    rate_limiter.check(client_host)
