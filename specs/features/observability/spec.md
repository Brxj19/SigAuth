# Feature: Structured Logging & Health Checks

**Status:** Draft
**Priority:** P0 (Tier 0 — fix before launch)
**Depends on:** None

## Overview

Vaultic has no application logging. Zero. No `import logging`, no `logger`, no `structlog`, nothing. The only signal is the audit_log table (which is for user-facing audit, not ops). When something goes wrong in production, there is no way to diagnose it except reading the raw uvicorn access log. The health check exists but leaks internal error messages. This spec adds structured logging and hardens the health infrastructure.

---

## Requirements

### OBS-01: Structured Logging (HIGH)

- The system MUST use `structlog` for all application logging. structlog produces JSON-formatted log lines by default, which are parseable by any log aggregator (Datadog, Grafana Loki, ELK, CloudWatch).
- The system MUST configure a single logging setup in `backend/app/logging_config.py` that:
  - Outputs JSON in production (`ENVIRONMENT=production`)
  - Outputs human-readable colored output in development (`ENVIRONMENT=development`)
  - Sets the root log level from an `LOG_LEVEL` environment variable (default: `INFO`)
  - Silences noisy third-party loggers (`sqlalchemy.engine` → WARNING, `uvicorn.access` → WARNING)

- Every log line MUST include:
  - `timestamp` (ISO 8601 UTC)
  - `level` (debug, info, warning, error, critical)
  - `event` (what happened — e.g., `"auth.login.success"`, `"token.issued"`, `"db.query.slow"`)
  - `request_id` (a UUID assigned per request via middleware — for correlating logs)
  - `logger` (module name)

- The system MUST add a `RequestIdMiddleware` that:
  - Generates a UUID for each incoming request
  - Stores it in a `contextvars.ContextVar` so all code in the request can access it
  - Returns it in the `X-Request-Id` response header
  - Accepts an incoming `X-Request-Id` header from reverse proxies (use it instead of generating one)

### OBS-02: What to Log (HIGH)

The system MUST log the following events at the specified levels:

| Event | Level | Fields |
|---|---|---|
| Request started | INFO | `method`, `path`, `client_ip`, `request_id` |
| Request completed | INFO | `method`, `path`, `status_code`, `duration_ms`, `request_id` |
| Login success | INFO | `user_id`, `org_id`, `client_id`, `ip_address` |
| Login failure | WARNING | `attempted_email`, `ip_address`, `reason` |
| Account locked | WARNING | `user_id`, `ip_address`, `failed_attempts` |
| Token issued | INFO | `token_type`, `user_id`, `client_id`, `jti`, `expires_in` |
| Token revoked | INFO | `jti`, `reason`, `user_id` |
| Refresh token reuse detected | WARNING | `user_id`, `client_id`, `jti` |
| Rate limit exceeded | WARNING | `ip_address`, `path`, `limit`, `window` |
| Database query slow (>500ms) | WARNING | `query` (first 200 chars), `duration_ms` |
| Database connection error | ERROR | `error_type`, `message` |
| Redis connection error | ERROR | `error_type`, `message` |
| Unhandled exception | ERROR | `exception_type`, `message`, `traceback` (truncated) |
| Application startup | INFO | `version`, `environment`, `log_level` |
| Application shutdown | INFO | `reason` |

The system MUST NOT log:
- Passwords (even failed ones)
- Full tokens (JWTs, refresh tokens) — log only the `jti`
- MFA secrets or recovery codes
- Full request bodies on auth endpoints
- Full SQL queries with parameter values in production

### OBS-03: Request Logging Middleware (HIGH)

- The system MUST replace or supplement the uvicorn access log with a structured request/response logging middleware.
- The middleware MUST log: method, path, status code, response time in milliseconds, client IP, request_id.
- The middleware MUST NOT log the request or response body (sensitive data risk).
- Requests to `/health` and `/health/ready` SHOULD be logged at DEBUG level (not INFO) to avoid log noise from health check polling.

### OBS-04: Health Check Hardening (MEDIUM)

The current health check at `/health/ready` is good but needs fixes:

- The system MUST NOT include internal error messages in health check responses. Currently it returns `f"error: {str(e)}"` which can expose database hostnames, Redis connection strings, or internal errors.
- The error response MUST be: `{"db": "error", "redis": "error"}` — no details.
- Detailed health check errors MUST be logged server-side at ERROR level.
- The system SHOULD add a `/health/live` endpoint that returns 200 immediately (no dependency checks). Kubernetes uses this for liveness probes — it should never fail unless the process is dead.
- The system SHOULD add version information to `/health`:
  ```json
  {
    "status": "ok",
    "version": "0.1.0",
    "environment": "production",
    "timestamp": "2026-11-29T12:00:00Z"
  }
  ```

### OBS-05: Slow Query Detection (LOW)

- The system SHOULD add a SQLAlchemy event listener that logs queries taking longer than 500ms.
- The log MUST include the query text (first 200 chars, no parameter values) and duration.
- This is for development/debugging — it SHOULD be configurable via `SLOW_QUERY_THRESHOLD_MS` environment variable.

### OBS-06: Error Handling (MEDIUM)

- The system MUST add a global exception handler that:
  - Catches all unhandled exceptions
  - Logs the full traceback at ERROR level with the request_id
  - Returns a generic HTTP 500 response: `{"error": "internal_server_error", "error_description": "An unexpected error occurred", "request_id": "..."}`
  - The `request_id` in the response allows ops to find the matching log entry
- The system MUST NOT return Python tracebacks in HTTP responses in production.

---

## Out of Scope

- Metrics (Prometheus, StatsD) — Tier 2+
- Distributed tracing (OpenTelemetry) — Tier 2+
- Log shipping/aggregation infrastructure — deployment concern
- Uptime monitoring / alerting — infrastructure concern
- APM (Application Performance Monitoring) — Tier 2+

---

## Decisions (resolved)

- [x] **Logging library:** Use `structlog` (configured to route stdlib/uvicorn loggers through the same JSON processor). Context-bound fields (`request_id`, `org_id`, `user_id`) are cleaner and less error-prone.
- [x] **Log streams:** Single stdout JSON stream with a `log_type` field (`"access"` vs `"app"`). Container-native log collectors route by JSON field without juggling multiple files.
