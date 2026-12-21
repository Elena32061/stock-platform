import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from app.database import init_db
from app.routers import dashboard, stock, portfolio, signals, alerts, api, action, principles
from app.services.scheduler import start_scheduler, stop_scheduler
from app.services.http import close_http_client
from app.services.stock_enrichment import cancel_refresh_tasks
from app.templating import STATIC_DIR

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    logger.info("Database initialized")
    try:
        start_scheduler()
    except Exception:
        logger.exception("Scheduler failed to start")
    yield
    try:
        stop_scheduler()
    except Exception:
        logger.exception("Scheduler failed to stop")
    await cancel_refresh_tasks()
    await close_http_client()
    logger.info("Scheduler stopped")


app = FastAPI(title="Stock Platform", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

app.include_router(dashboard.router)
app.include_router(stock.router)
app.include_router(portfolio.router)
app.include_router(signals.router)
app.include_router(alerts.router)
app.include_router(action.router)
app.include_router(principles.router)
app.include_router(api.router)
