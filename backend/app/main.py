"""PREVENTIQ AI — FastAPI Application Entrypoint (v2.0 — 45 Tables, Live Integrations & 14-Layer Digital Twin)."""

from __future__ import annotations

import logging
import os
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse

# Ensure project root & backend are importable cleanly from any CWD
PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = Path(__file__).resolve().parents[1]
for p in (str(PROJECT_ROOT), str(BACKEND_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

# Load .env cleanly before Sentry SDK & settings initialization
from dotenv import load_dotenv  # noqa: E402
load_dotenv(PROJECT_ROOT / ".env", override=False)

# Initialize Sentry SDK 3.x BEFORE FastAPI() so auto-instrumentation captures all transactions & errors
from app.integrations.services import init_sentry  # noqa: E402
SENTRY_ACTIVE = init_sentry(app_mode="fastapi")

from prometheus_client import Counter, Histogram, generate_latest  # noqa: E402

from app.api.v1 import assets, auth, benchmarks, data, foundation, intelligence, iot, operations, platform, twins  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.db.session import Base, SessionLocal, engine  # noqa: E402
from app.middleware.security import RequestContextAndSecurityMiddleware  # noqa: E402
from app.models import entities as _models  # noqa: E402, F401
from app.services.audit import seed_sensor_definitions  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("preventiq.main")

# Prometheus operational metrics (scraped by Grafana / Prometheus / Alloy)
HTTP_REQUESTS_TOTAL = Counter(
    "preventiq_http_requests_total",
    "Total HTTP requests served by PREVENTIQ AI API",
    ["method", "path", "status"],
)
HTTP_REQUEST_LATENCY = Histogram(
    "preventiq_http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "path"],
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.ensure_runtime_dirs()
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_sensor_definitions(db)
    logger.info("PREVENTIQ AI backend v2.0 initialized (45 ORM tables ready, Sentry=%s).", SENTRY_ACTIVE)
    yield


app = FastAPI(
    title="PREVENTIQ AI API",
    description=(
        "Enterprise-grade predictive maintenance, live IoT (ThingsBoard), sensor trust validation, "
        "anomaly detection, explainable fault investigation, Bayesian causal reasoning, "
        "14-layer component-aware Digital Twin simulation, and human-supervised decision intelligence API."
    ),
    version="2.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)
app.add_middleware(RequestContextAndSecurityMiddleware, max_requests_per_minute=300)


@app.middleware("http")
async def prometheus_metrics_middleware(request: Request, call_next):
    t0 = time.perf_counter()
    resp = await call_next(request)
    dur = time.perf_counter() - t0
    if request.url.path != "/metrics":
        # Normalize dynamic UUID segments to keep Prometheus cardinality bounded
        clean_path = "/".join(
            "{id}" if (len(seg) >= 24 and "-" in seg) else seg
            for seg in request.url.path.split("/")
        )
        HTTP_REQUESTS_TOTAL.labels(method=request.method, path=clean_path, status=str(resp.status_code)).inc()
        HTTP_REQUEST_LATENCY.labels(method=request.method, path=clean_path).observe(dur)
    return resp


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    req_id = getattr(request.state, "request_id", "unknown")
    logger.exception("Unhandled server error [%s]: %s", req_id, exc)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "An internal processing error occurred. Please retry or check server logs with the request ID.",
            "request_id": req_id,
        },
        headers={"X-Request-ID": req_id},
    )


# Prometheus / Grafana metrics endpoint
@app.get("/metrics", include_in_schema=False)
def metrics():
    return PlainTextResponse(generate_latest().decode("utf-8"), media_type="text/plain; version=0.0.4")


# Guarded Sentry verification route (disabled in production!)
@app.get("/sentry-debug", include_in_schema=False)
async def trigger_sentry_error():
    if os.getenv("APP_ENV", "development").lower() == "production":
        raise HTTPException(status_code=404, detail="Not found")
    _ = 1 / 0


# Mount all versioned v1 routers
api_prefix = "/api/v1"
app.include_router(auth.router, prefix=api_prefix)
app.include_router(assets.router, prefix=api_prefix)
app.include_router(data.router, prefix=api_prefix)
app.include_router(intelligence.router, prefix=api_prefix)
app.include_router(twins.router, prefix=api_prefix)
app.include_router(iot.router, prefix=api_prefix)
app.include_router(benchmarks.router, prefix=api_prefix)
app.include_router(foundation.router, prefix=api_prefix)
app.include_router(operations.router, prefix=api_prefix)
app.include_router(platform.router, prefix=api_prefix)


@app.get("/")
def root():
    return {
        "name": settings.APP_NAME,
        "version": "2.0.0",
        "tagline": "From Equipment Failure to Intelligent Prevention.",
        "sentry_active": SENTRY_ACTIVE,
        "docs": "/api/docs",
        "metrics": "/metrics",
        "health": "/api/v1/health",
    }
