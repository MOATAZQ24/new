# ==============================================================================
# Investor Gate OS (IGOS) - Technical Operations Platform
# Original Developer: Moataz Qasem (2026)
# Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
# ==============================================================================

import logging
import re
from urllib.parse import urlparse
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.core.config import settings
from app.core.database import SessionLocal, init_db
from app.api.v1.router import api_router
from app.core.telemetry import metrics_collector, TelemetryMiddleware

logging.basicConfig(
    level=logging.INFO if not settings.DEBUG else logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.validate_production_security()
    init_db()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="نظام إدارة الأصول التقنية ومكتب المساعدة والعمليات للشركات المتعددة - Investor Gate",
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    openapi_url="/openapi.json" if settings.DEBUG else None,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=settings.cors_origin_regex,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "X-Company-ID",
        "X-CSRF-Token",
        "Idempotency-Key",
        "Accept",
        "Origin",
        "X-Requested-With",
    ],
)
app.add_middleware(TelemetryMiddleware)


def _is_origin_allowed(origin: str) -> bool:
    clean = (origin or "").strip().rstrip("/")
    if not clean:
        return False
    allowed = [o.strip().rstrip("/") for o in settings.cors_origins_list]
    if clean in allowed:
        return True
    if settings.cors_origin_regex and re.match(settings.cors_origin_regex, clean):
        return True
    return False


@app.middleware("http")
async def csrf_and_security_headers_middleware(request: Request, call_next):
    # Defense-in-depth CSRF Origin/Referer verification for cookie-authenticated mutations
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.cookies.get("session_token"):
        origin = request.headers.get("origin")
        referer = request.headers.get("referer")
        check_origin = origin
        if not check_origin and referer:
            parsed = urlparse(referer)
            if parsed.scheme and parsed.netloc:
                check_origin = f"{parsed.scheme}://{parsed.netloc}"

        if check_origin:
            host = request.headers.get("host", "")
            same_host = host and urlparse(check_origin).netloc.lower() == host.lower()
            if not same_host and not _is_origin_allowed(check_origin):
                return JSONResponse(
                    status_code=403,
                    content={"detail": "تم رفض الطلب لعدم تطابق مصدر الحماية (CSRF Origin Check Failed)"},
                )

    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response

app.include_router(api_router, prefix="/api")


@app.get("/api/v1/metrics")
@app.get("/metrics")
def get_metrics(format: str = "json"):
    if format == "prometheus":
        from fastapi.responses import PlainTextResponse
        return PlainTextResponse(metrics_collector.get_prometheus_text(), media_type="text/plain; version=0.0.4")
    return metrics_collector.get_summary()


@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "original_developer": "Moataz Qasem",
        "provenance_framework": "IGOS-DAPF",
    }


@app.get("/api/ready")
def readiness_check():
    db = SessionLocal()
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ready", "database": "connected"}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Database not ready: {exc}")
    finally:
        db.close()


@app.get("/")
def root():
    return {
        "message": "Investor Gate IT Operations Management API",
        "docs": "/docs",
        "api_v1": "/api/v1",
        "original_developer": "Moataz Qasem",
        "attribution_framework": "IGOS-DAPF (2026)",
    }
