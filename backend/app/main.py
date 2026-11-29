"""FastAPI application: router registration, middleware, startup."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app import __version__
from app.branding import PLATFORM_DESCRIPTION, PRODUCT_NAME
from app.config import settings, validate_security_configuration
from app.database import engine
from app.logging_config import get_logger, request_id_ctx, setup_logging
from app.middleware.audit_middleware import AuditMiddleware
from app.middleware.dynamic_cors import DynamicCORSMiddleware
from app.middleware.rate_limit import RateLimitMiddleware
from app.middleware.request_id import RequestIdMiddleware
from app.middleware.request_logging import RequestLoggingMiddleware
from app.middleware.security_headers import SecurityHeadersMiddleware, apply_security_headers
from app.redis_client import close_redis_pool, get_redis_pool
from app.routers import (
    applications,
    audit,
    auth,
    developer_docs,
    email_deliveries,
    groups,
    health,
    me,
    notifications,
    organizations,
    permissions,
    roles,
    sessions,
    users,
)
from app.utils.jwt_utils import initialize_keys

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: security validation, startup, and shutdown events."""
    setup_logging()
    validate_security_configuration(settings)
    initialize_keys()
    await get_redis_pool()
    logger.info("app_started", environment=settings.ENVIRONMENT)
    yield
    logger.info("app_shutting_down")
    await close_redis_pool()
    await engine.dispose()


class _SafeRouteErrorMiddleware:
    """Pure ASGI error barrier inside CORS & SecurityHeaders so 500s keep CORS + security headers."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        response_started = False

        async def send_wrapper(message):
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        except Exception:
            logger.exception(
                "unhandled_route_error",
                method=scope.get("method", "HTTP"),
                path=scope.get("path", ""),
            )
            if not response_started:
                rid = request_id_ctx.get("")
                body: dict = {
                    "error": "server_error",
                    "error_description": "Internal server error",
                }
                if rid:
                    body["request_id"] = rid
                resp = JSONResponse(status_code=500, content=body)
                await resp(scope, receive, send)


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    enable_docs = settings.is_development

    application = FastAPI(
        title=PRODUCT_NAME,
        description=PLATFORM_DESCRIPTION,
        version=__version__,
        lifespan=lifespan,
        docs_url="/api/docs" if enable_docs else None,
        redoc_url="/api/redoc" if enable_docs else None,
        openapi_url="/api/openapi.json" if enable_docs else None,
    )

    # Outermost fallback handler (ServerErrorMiddleware): still stamps SEC-02 security headers
    # even if a middleware itself raises an unhandled exception.
    @application.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception(
            "unhandled_exception",
            method=request.method,
            path=request.url.path,
        )
        rid = request_id_ctx.get("")
        body: dict = {
            "error": "server_error",
            "error_description": "Internal server error",
        }
        if rid:
            body["request_id"] = rid
        resp = JSONResponse(status_code=500, content=body)
        apply_security_headers(resp.headers, request.url.path)
        return resp

    # ─── Middleware (Starlette executes LIFO: last registered = outermost) ──
    application.add_middleware(AuditMiddleware)
    application.add_middleware(RateLimitMiddleware)
    application.add_middleware(_SafeRouteErrorMiddleware)
    application.add_middleware(DynamicCORSMiddleware)
    application.add_middleware(SecurityHeadersMiddleware)
    application.add_middleware(RequestLoggingMiddleware)
    application.add_middleware(RequestIdMiddleware)

    # ─── Register Routers ──────────────────────────────────────────────────
    application.include_router(auth.router)
    application.include_router(organizations.router)
    application.include_router(organizations.org_router)
    application.include_router(applications.router)
    application.include_router(users.router)
    application.include_router(groups.router)
    application.include_router(roles.router)
    application.include_router(permissions.router)
    application.include_router(sessions.router)
    application.include_router(me.router)
    application.include_router(audit.router)
    application.include_router(email_deliveries.admin_router)
    application.include_router(email_deliveries.org_router)
    application.include_router(notifications.router)
    application.include_router(developer_docs.router)
    application.include_router(health.router)

    # ─── Root endpoint ─────────────────────────────────────────────────────
    @application.get("/")
    async def root():
        payload = {
            "name": PRODUCT_NAME,
            "version": __version__,
            "developer_docs": "/docs",
            "health": "/health",
            "openid_configuration": "/api/v1/.well-known/openid-configuration",
        }
        if settings.is_development:
            payload["api_docs"] = "/api/docs"
        return payload

    return application


app = create_app()
