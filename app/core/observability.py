import time
import uuid
from collections import defaultdict
from typing import Dict
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.logging import logger


class MetricsCollector:
    """In-process OpenTelemetry-compatible request metrics tracker."""

    def __init__(self):
        self.request_count: int = 0
        self.error_count: int = 0
        self.total_latency_ms: float = 0.0
        self.status_counts: Dict[int, int] = defaultdict(int)
        self.route_counts: Dict[str, int] = defaultdict(int)

    def record(self, path: str, status_code: int, duration_ms: float) -> None:
        self.request_count += 1
        self.total_latency_ms += duration_ms
        self.status_counts[status_code] += 1
        self.route_counts[path] += 1
        if status_code >= 500:
            self.error_count += 1

    def snapshot(self) -> Dict[str, object]:
        avg_ms = round(self.total_latency_ms / self.request_count, 2) if self.request_count else 0.0
        return {
            "request_count": self.request_count,
            "error_count": self.error_count,
            "average_latency_ms": avg_ms,
            "status_counts": dict(self.status_counts),
        }


metrics_collector = MetricsCollector()


class ObservabilityMiddleware(BaseHTTPMiddleware):
    """Attaches X-Request-ID correlation header, security headers, and structured latency logs."""

    async def dispatch(self, request: Request, call_next) -> Response:
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        t0 = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception as exc:
            dur = round((time.perf_counter() - t0) * 1000, 2)
            metrics_collector.record(request.url.path, 500, dur)
            logger.error(
                "http.request.error request_id=%s method=%s path=%s duration_ms=%.2f error=%s",
                req_id,
                request.method,
                request.url.path,
                dur,
                type(exc).__name__,
            )
            raise

        dur = round((time.perf_counter() - t0) * 1000, 2)
        metrics_collector.record(request.url.path, response.status_code, dur)
        response.headers["X-Request-ID"] = req_id
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        logger.info(
            "http.request.completed request_id=%s method=%s path=%s status=%s duration_ms=%.2f",
            req_id,
            request.method,
            request.url.path,
            response.status_code,
            dur,
        )
        return response
