import logging
import time
from contextvars import ContextVar

from starlette.middleware.base import BaseHTTPMiddleware

log = logging.getLogger("uvicorn.error")   # uvicorn already prints this logger, locally and on Render

_calls: ContextVar[list | None] = ContextVar("db_calls", default=None)


def record(name: str, ms: float) -> None:
    """Note one database call for the page being built (does nothing outside a page)."""
    calls = _calls.get()
    if calls is not None:
        calls.append((name, ms))




def summary(path: str, total_ms: float, calls: list) -> str:
    """One readable line, e.g. 'GET /stock 412ms · 5 db calls 380ms · slowest: v_stock 120ms, v_nav_counts 90ms'."""
    db_ms = sum(ms for _, ms in calls)
    slowest = ", ".join(f"{name} {ms:.0f}ms" for name, ms in sorted(calls, key=lambda c: -c[1])[:3])
    return f"{path} {total_ms:.0f}ms · {len(calls)} db calls {db_ms:.0f}ms" + (f" · slowest: {slowest}" if slowest else "")





class TimingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        if request.url.path.startswith("/static"):
            return await call_next(request)
        calls: list = []
        token = _calls.set(calls)
        start = time.perf_counter()
        try:
            return await call_next(request)
        finally:
            log.info("timing %s", summary(f"{request.method} {request.url.path}", (time.perf_counter() - start) * 1000, calls))
            _calls.reset(token)


def setup_timing(app) -> None:
    app.add_middleware(TimingMiddleware)