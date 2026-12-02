"""Bazaar AI FastAPI application entry point (Stage 2).

Runs idempotent migrations, seeds reference data, configures structured error
responses and mounts every REST router under `/api`. Interactive Swagger docs
are available at `/docs`.
"""

from contextlib import asynccontextmanager
import os

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.core.database import backfill_product_approval, migrate_database
from app.core.logging_config import logger
from app.seed_data import seed_database

from app.routers.auth import router as auth_router
from app.routers.categories import router as categories_router
from app.routers.stores import router as stores_router
from app.routers.products import router as products_router
from app.routers.orders import router as orders_router
from app.routers.complaints import router as complaints_router
from app.routers.analytics import router as analytics_router
from app.routers.suppliers import router as suppliers_router
from app.routers.ai import router as ai_router
from app.routers.wishlist import router as wishlist_router
from app.routers.offers import router as offers_router
from app.routers.delivery import router as delivery_router
from app.routers.lists import router as lists_router
from app.routers.cart import router as cart_router
from app.routers.customers import router as customers_router
from app.routers.notifications import router as notifications_router
from app.routers.reviews import router as reviews_router
from app.routers.admin import router as admin_router

APP_VERSION = "2.0.0"


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Bazaar AI backend v%s", APP_VERSION)

    # 1. Migrate first so legacy tables are renamed before create_all runs.
    try:
        changes = migrate_database()
        if changes:
            logger.info("Applied %d database schema change(s).", changes)
    except Exception as exc:  # pragma: no cover - startup resilience
        logger.exception("Database migration failed: %s", exc)

    # 2. Seed roles/categories and optional demo data (idempotent).
    try:
        seed_database()
    except Exception as exc:  # pragma: no cover - startup resilience
        logger.exception("Database seed failed: %s", exc)

    # 3. Backfill per-product approval for shops approved before the workflow existed.
    try:
        backfilled = backfill_product_approval()
        if backfilled:
            logger.info("Backfilled approval_status for %d product(s).", backfilled)
    except Exception as exc:  # pragma: no cover - startup resilience
        logger.exception("Product approval backfill failed: %s", exc)

    # 4. Ensure upload directories exist.
    for folder in ("complaints", "ai"):
        os.makedirs(os.path.join("uploads", folder), exist_ok=True)

    yield
    logger.info("Bazaar AI backend stopped")


app = FastAPI(
    title=settings.PROJECT_NAME,
    description=(
        "Bazaar AI — AI-Powered Multi-Store Commerce and Business Management "
        "Platform. One Marketplace. Every Local Business."
    ),
    version=APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Consistent error responses
# ---------------------------------------------------------------------------
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    logger.warning(
        "HTTP %s on %s %s: %s", exc.status_code, request.method, request.url.path, exc.detail
    )
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": {"code": exc.status_code, "message": exc.detail},
            "detail": exc.detail,
        },
        headers=exc.headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = [
        {
            "location": list(error.get("loc", [])),
            "message": error.get("msg", "Invalid value"),
            "type": error.get("type", "value_error"),
        }
        for error in exc.errors()
    ]
    logger.warning(
        "Validation failed on %s %s: %d error(s)",
        request.method,
        request.url.path,
        len(errors),
    )
    return JSONResponse(
        status_code=422,
        content={
            "success": False,
            "error": {"code": 422, "message": "Request validation failed"},
            "detail": errors,
        },
    )


@app.exception_handler(ValidationError)
async def model_validation_exception_handler(request: Request, exc: ValidationError):
    logger.warning("Service validation failed on %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(
        status_code=422,
        content={
            "success": False,
            "error": {"code": 422, "message": "Request validation failed"},
            "detail": exc.errors(),
        },
    )


@app.exception_handler(IntegrityError)
async def integrity_exception_handler(request: Request, exc: IntegrityError):
    logger.warning("Database integrity conflict on %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(
        status_code=409,
        content={
            "success": False,
            "error": {"code": 409, "message": "The request conflicts with existing data."},
            "detail": "The request conflicts with existing data.",
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": {"code": 500, "message": "Internal server error"},
            "detail": "Internal server error",
        },
    )


# ---------------------------------------------------------------------------
# routers
# ---------------------------------------------------------------------------
api_prefix = "/api"
for router in (
    auth_router,
    categories_router,
    stores_router,
    products_router,
    orders_router,
    complaints_router,
    analytics_router,
    suppliers_router,
    ai_router,
    wishlist_router,
    offers_router,
    delivery_router,
    lists_router,
    cart_router,
    customers_router,
    notifications_router,
    reviews_router,
    admin_router,
):
    app.include_router(router, prefix=api_prefix)


@app.get("/api/health", tags=["Health"])
def health_check():
    return {
        "status": "healthy",
        "platform": settings.PROJECT_NAME,
        "tagline": settings.TAGLINE,
        "version": APP_VERSION,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8010, reload=True)
