from contextlib import asynccontextmanager
from pathlib import Path
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.auth_routes import auth_router
from app.api.routes import router as v1_router
from app.core.config import get_settings
from app.core.exceptions import BondXError
from app.core.logging import configure_logging, get_logger
from app.core.rate_limit import RateLimitMiddleware
from app.database.base import Base
from app.database.seed import seed_database
from app.database.session import check_database_health, get_engine, get_session_factory
import app.models  # noqa: F401

settings = get_settings()
configure_logging(settings.log_level)
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting BondX backend service...")
    # Ensure schema exists if running without external migration runner (e.g., local SQLite dev)
    Base.metadata.create_all(bind=get_engine())
    session_factory = get_session_factory()
    db = session_factory()
    try:
        seed_database(db)
    except Exception as exc:
        logger.error(f"Startup seed warning: {exc}")
    finally:
        db.close()
    yield
    logger.info("Shutting down BondX backend gracefully...")
    get_engine().dispose()


app = FastAPI(
    title="BondX Fixed-Income Pricing & Analytics API",
    version="1.0.0",
    description=(
        "Deterministic, high-throughput bond pricing engine with cash-flow generation, "
        "day-count conventions, Brent YTM solver, duration/convexity risk analytics, "
        "market yield curves, and simulated demand elasticity."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(
    RateLimitMiddleware,
    requests_per_minute=settings.rate_limit_requests_per_minute,
)


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    request_id = str(uuid.uuid4())[:8]
    t0 = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.3f}"
    logger.info(
        "HTTP request completed",
        extra={
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "status_code": response.status_code,
            "latency_ms": round(elapsed_ms, 3),
        },
    )
    return response


@app.exception_handler(BondXError)
async def bondx_exception_handler(_request: Request, exc: BondXError):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.error_code,
            "message": exc.message,
            "details": exc.details,
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "error": "VALIDATION_ERROR",
            "message": "Input validation failed.",
            "details": exc.errors(),
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception):
    logger.exception("Unhandled internal error", exc_info=exc)
    return JSONResponse(
        status_code=500,
        content={
            "error": "INTERNAL_SERVER_ERROR",
            "message": "An unexpected internal error occurred.",
        },
    )


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "healthy", "service": settings.app_name}


@app.get("/ready", tags=["Health"])
def readiness_check():
    db_ok = check_database_health()
    status_code = 200 if db_ok else 503
    return JSONResponse(
        status_code=status_code,
        content={
            "status": "ready" if db_ok else "unavailable",
            "database": "connected" if db_ok else "disconnected",
        },
    )


app.include_router(auth_router, prefix=settings.api_v1_prefix)
app.include_router(v1_router, prefix=settings.api_v1_prefix)

# Serve built SPA frontend when running via standalone single-container Dockerfile
_STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
if _STATIC_DIR.is_dir():
    _assets_dir = _STATIC_DIR / "assets"
    if _assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(_assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        if full_path.startswith(("api/", "docs", "redoc", "openapi.json", "health", "ready")):
            return JSONResponse(status_code=404, content={"error": "NOT_FOUND", "message": "Endpoint not found."})
        candidate = _STATIC_DIR / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(_STATIC_DIR / "index.html"))
