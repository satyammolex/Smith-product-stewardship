import os
import time
import json
import logging
from collections import defaultdict, deque

from starlette.datastructures import Headers
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        if os.getenv("APP_ENV", "local").strip().lower() == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response


class StructuredLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        client = request.client.host if request.client else "unknown"
        logging.getLogger("stewardship.request").info(
            json.dumps(
                {
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                    "client": client,
                },
                sort_keys=True,
            )
        )
        return response


class RequestSizeMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        raw_limit = os.getenv("MAX_REQUEST_BYTES", "1048576").strip()
        try:
            limit = max(1, int(raw_limit))
        except ValueError:
            limit = 1048576

        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > limit:
                    return JSONResponse(
                        status_code=413,
                        content={"detail": "Request body exceeds the configured size limit"},
                    )
            except ValueError:
                pass
        body = await request.body()
        if len(body) > limit:
            return JSONResponse(
                status_code=413,
                content={"detail": "Request body exceeds the configured size limit"},
            )
        return await call_next(request)


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        self.requests = defaultdict(deque)

    async def dispatch(self, request, call_next):
        try:
            limit = max(1, int(os.getenv("RATE_LIMIT_REQUESTS", "120")))
            window = max(1, int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60")))
        except ValueError:
            limit, window = 120, 60

        client_ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        timestamps = self.requests[client_ip]
        while timestamps and now - timestamps[0] >= window:
            timestamps.popleft()
        if len(timestamps) >= limit:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded"},
                headers={"Retry-After": str(window)},
            )
        timestamps.append(now)
        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(limit)
        remaining = max(0, limit - len(timestamps))
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response
