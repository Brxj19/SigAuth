"""Pure ASGI HTTP security headers middleware (SEC-02)."""

from __future__ import annotations

from urllib.parse import urlparse

from starlette.datastructures import MutableHeaders

from app.config import settings

# Public OIDC discovery endpoints SHOULD remain cacheable by Relying Parties
_PUBLIC_CACHEABLE_API_PATHS = frozenset(
    {
        "/api/v1/.well-known/openid-configuration",
        "/api/v1/.well-known/jwks.json",
    }
)

_DEV_DOCS_PATHS = frozenset({"/api/docs", "/api/redoc"})

_DEV_DOCS_CSP = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "img-src 'self' data: https:; "
    "frame-ancestors 'none'; "
    "form-action 'self'"
)


def build_csp_header(path: str = "") -> str:
    """Build the Content-Security-Policy header value from settings."""
    if settings.is_development and path in _DEV_DOCS_PATHS:
        return _DEV_DOCS_CSP

    policy = settings.CSP_POLICY.strip()
    # In local dev, allow loading the console logo over http://ADMIN_CONSOLE_URL
    if settings.is_development and "img-src " in policy:
        parsed_console = urlparse(settings.ADMIN_CONSOLE_URL)
        if parsed_console.scheme == "http" and parsed_console.netloc:
            dev_console_origin = f"http://{parsed_console.netloc}"
            if dev_console_origin not in policy:
                policy = policy.replace("img-src ", f"img-src {dev_console_origin} ", 1)

    report_uri = (settings.CSP_REPORT_URI or "").strip()
    if report_uri:
        policy = f"{policy.rstrip(';')}; report-uri {report_uri}"
    return policy


def apply_security_headers(headers: MutableHeaders, path: str = "") -> None:
    """Stamp all SEC-02 HTTP security headers onto a mutable headers mapping."""
    is_https_issuer = settings.ISSUER_URL.strip().lower().startswith("https://")
    should_no_store = (
        path.startswith("/api/v1/") and path not in _PUBLIC_CACHEABLE_API_PATHS
    )

    headers["X-Content-Type-Options"] = "nosniff"
    headers["X-Frame-Options"] = "DENY"
    headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    headers["Content-Security-Policy"] = build_csp_header(path)

    if is_https_issuer:
        headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

    if should_no_store:
        headers["Cache-Control"] = "no-store"
        headers["Pragma"] = "no-cache"


class SecurityHeadersMiddleware:
    """Outermost pure-ASGI middleware that stamps security headers on all HTTP responses."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                apply_security_headers(headers, path)
            await send(message)

        await self.app(scope, receive, send_wrapper)
