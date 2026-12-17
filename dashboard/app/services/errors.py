"""The 404 page ("This stop isn't on our route") and the 500 page ("We hit a bump on the route")."""
import logging
import secrets
from urllib.parse import urlparse

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import RedirectResponse
from starlette.exceptions import HTTPException

from ..templating import templates

log = logging.getLogger("uvicorn.error")   # same log as the timing lines

# the stop buttons on the 404 page
STOPS = [("Today’s check", "/today"), ("Orders", "/orders"), ("Customers", "/customers"), ("Stock", "/stock")]

def back_link(request: Request) -> str:
    """The page you came from on this site, or Today's check."""
    came_from = urlparse(request.headers.get("referer", ""))
    if came_from.netloc == request.url.netloc and came_from.path != request.url.path:
        return came_from.path + (f"?{came_from.query}" if came_from.query else "")
    return "/today"

def error_code() -> str:
    """A short code like ERR-7F3A. The same code is in the log, next to what broke."""
    return "ERR-" + secrets.token_hex(2).upper()

def setup_error_pages(app: FastAPI) -> None:
    """Switches on the two pages, and sends /favicon.ico to the real icon."""

    @app.exception_handler(HTTPException)
    async def not_found(request: Request, exc: HTTPException):
        if exc.status_code != 404:
            return await http_exception_handler(request, exc)      # other answers stay as they were
        return templates.TemplateResponse(request, "404.html", {"stops": STOPS, "back": back_link(request)},
                                          status_code=404)

    @app.exception_handler(Exception)
    async def server_error(request: Request, exc: Exception):
        code = error_code()
        log.error("%s on %s %s", code, request.method, request.url.path, exc_info=exc)   # path only, never query words
        again = request.url.path if request.method == "GET" else back_link(request)
        return templates.TemplateResponse(request, "500.html", {"code": code, "again": again}, status_code=500)

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon():
        return RedirectResponse("/static/img/favicon.svg", status_code=301)


    