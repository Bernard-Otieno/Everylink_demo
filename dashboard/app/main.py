
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .config import check_settings
from .routers import auth, customers, stats, today, stock, orders, prices, riders, undo
from .services.security import setup_security
from .services.nav_service import setup_nav_cache
from .services.timing import setup_timing
from .services.errors import setup_error_pages

check_settings()

app = FastAPI(title="Everylink", docs_url=None, redoc_url=None, openapi_url=None)
setup_security(app)
setup_timing(app)
setup_nav_cache(app)
setup_error_pages(app)

app.mount("/static", StaticFiles(directory=str(Path(__file__).parent / "static")), name="static")
app.include_router(auth.router)
app.include_router(auth.router)
app.include_router(today.router)
app.include_router(today.router)
app.include_router(stats.router)
app.include_router(stock.router)
app.include_router(orders.router)
app.include_router(prices.router)
app.include_router(riders.router)
app.include_router(customers.router)
app.include_router(undo.router)