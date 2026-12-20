"""Security headers, request ID correlation, structured logging, and rate limiting."""

from __future__ import annotations

import logging
import time
import uuid
from collections import defaultdict, deque

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

logger = logging.getLogger("preventiq.api")


class RequestContextAndSecurityMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, max_requests_per_minute: int = 240):
        super().__init__(app)
        self.max_rpm = max_requests_per_minute
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next):
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = req_id
        client_ip = request.client.host if request.client else "unknown"

        # Lightweight sliding-window rate limit (exempt health checks)
        if not request.url.path.endswith(("/health", "/ready", "/version")):
            now = time.monotonic()
            q = self._hits[client_ip]
            while q and (now - q[0]) > 60.0:
                q.popleft()
            if len(q) >= self.max_rpm:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Rate limit exceeded. Please wait before retrying.", "request_id": req_id},
                    headers={"X-Request-ID": req_id},
                )
            q.append(now)

        start = time.perf_counter()
        response: Response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 1)

        response.headers["X-Request-ID"] = req_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"

        logger.info(
            '{"request_id":"%s","method":"%s","path":"%s","status":%d,"duration_ms":%.1f,"ip":"%s"}',
            req_id, request.method, request.url.path, response.status_code, duration_ms, client_ip,
        )
        return response
