from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import ai, analysis, backtests, dashboard, health, ideas, journal, market, modules, opportunities, providers, readiness, reports, risk, scan, symbols, validation, watchlists
from app.core.config import get_settings
from app.core.disclaimer import NO_TRADING_CAPABILITY, NOT_FINANCIAL_ADVICE
from app.db.session import SessionLocal, init_db
from app.services.watchlists import load_seed_watchlist


settings = get_settings()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("truetrader")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting TrueTrader backend in research-only mode.")
    init_db()
    with SessionLocal() as db:
        load_seed_watchlist(db)
    yield
    logger.info("Stopping TrueTrader backend.")


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description=f"{NO_TRADING_CAPABILITY} {NOT_FINANCIAL_ADVICE}",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for router in (
    health.router,
    symbols.router,
    watchlists.router,
    market.router,
    dashboard.router,
    analysis.router,
    risk.router,
    backtests.router,
    validation.router,
    opportunities.router,
    journal.router,
    ai.router,
    reports.router,
    providers.router,
    readiness.router,
    ideas.router,
    scan.router,
    scan.scanner_router,
    modules.router,
):
    app.include_router(router, prefix=settings.api_prefix)


@app.get("/")
def root() -> dict:
    return {
        "name": settings.app_name,
        "api": settings.api_prefix,
        "docs": "/docs",
        "safety": NO_TRADING_CAPABILITY,
    }
