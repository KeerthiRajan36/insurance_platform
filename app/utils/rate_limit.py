import time
from collections import defaultdict

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.config import settings


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Simple in-memory sliding-window limiter, keyed by client IP.

    Good enough for a single-process demo/assignment. In production this would be
    backed by Redis so it works correctly across multiple worker processes.
    """

    def __init__(self, app):
        super().__init__(app)
        self._hits = defaultdict(list)
        self.limit = settings.RATE_LIMIT_PER_MINUTE
        self.window_seconds = 60

    async def dispatch(self, request, call_next):
        client_ip = request.client.host if request.client else "unknown"
        now = time.time()
        window_start = now - self.window_seconds

        recent = [t for t in self._hits[client_ip] if t > window_start]
        if len(recent) >= self.limit:
            return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded. Please try again shortly."})

        recent.append(now)
        self._hits[client_ip] = recent
        return await call_next(request)
