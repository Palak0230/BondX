import time
from collections import defaultdict, deque
from threading import Lock
from typing import Deque, Dict

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Thread-safe sliding-window per-client rate limiter."""

    def __init__(self, app, requests_per_minute: int = 1200) -> None:
        super().__init__(app)
        self.requests_per_minute = max(1, requests_per_minute)
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = Lock()

    async def dispatch(self, request: Request, call_next):
        if request.url.path in ("/health", "/ready"):
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        cutoff = now - 60.0

        with self._lock:
            dq = self._hits[client_ip]
            while dq and dq[0] < cutoff:
                dq.popleft()
            if len(dq) >= self.requests_per_minute:
                return JSONResponse(
                    status_code=429,
                    content={
                        "error": "RATE_LIMIT_EXCEEDED",
                        "message": "Too many requests. Please retry shortly.",
                    },
                )
            dq.append(now)

        return await call_next(request)
