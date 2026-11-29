# Feature: Python SDK

**Status:** Draft
**Priority:** P1 (Tier 1 — market entry)
**Depends on:** OIDC compliance (OIDC-01 through OIDC-08), Token revocation, Token introspection

## Overview

A first-party Python SDK for server-side integration with Vaultic. While the JS SDK handles the browser-side OIDC flow, the Python SDK handles what happens after — validating access tokens in API servers, fetching user info, and managing users/orgs programmatically via the Admin API.

This is the second most critical SDK. RevForge (a Python/FastAPI app) will be the first consumer. If the SDK doesn't work for RevForge's needs, it doesn't work for customers either.

**Package:** `vaultic` (PyPI)

---

## Requirements

### SDK-PY-01: Token Validation (HIGH)

- The SDK MUST validate access tokens (JWTs) locally without calling Vaultic on every request.
- Validation MUST check:
  - Signature (RS256 using the JWKS endpoint)
  - `exp` — not expired
  - `iss` — matches the expected Vaultic issuer URL
  - `aud` — matches the expected audience (client_id or custom audience)
- The SDK MUST cache the JWKS keys in memory and refresh when a `kid` is not found (key rotation support).
- The SDK MUST expose the validated claims as a typed object.

### SDK-PY-02: FastAPI Integration (HIGH)

- The SDK MUST provide a FastAPI dependency for route protection:

```python
from vaultic import VaulticAuth

auth = VaulticAuth(
    issuer="https://auth.example.com",
    audience="app_xxxxxxxxxxxx",
)

@app.get("/api/protected")
async def protected(user: User = Depends(auth.require_auth)):
    return {"user_id": user.sub, "email": user.email}
```

- `auth.require_auth` — raises `HTTPException(401)` if the token is missing or invalid.
- `auth.optional_auth` — returns `None` if no token, raises 401 only on invalid tokens.
- `auth.require_permissions("users:read", "org:admin")` — validates token claims include the required permissions.

### SDK-PY-03: JWKS Caching (HIGH)

- The SDK MUST fetch the JWKS from `{issuer}/.well-known/jwks.json`.
- Keys MUST be cached in memory with a configurable TTL (default: 1 hour).
- When a token's `kid` is not in the cache, the SDK MUST attempt one refresh before rejecting.
- The SDK MUST handle JWKS rotation gracefully (old key still validates until TTL expires).
- The SDK SHOULD use `httpx` (async) for HTTP calls, with `requests` as a sync fallback.

### SDK-PY-04: User Info (MEDIUM)

- `client.get_user(access_token)` — calls the `/userinfo` endpoint and returns a `User` object.
- `client.get_user_by_id(user_id)` — calls the Admin API (requires admin token).
- User objects MUST be Pydantic models for automatic validation and serialization.

### SDK-PY-05: Admin API Client (MEDIUM)

- The SDK MUST provide a client for Vaultic's Admin API:

```python
from vaultic import VaulticAdmin

admin = VaulticAdmin(
    issuer="https://auth.example.com",
    api_key="vaultic_admin_xxxx",
)

users = await admin.users.list(org_id="org_123")
user = await admin.users.get(user_id="usr_456")
await admin.users.update(user_id="usr_456", data={"is_active": False})
```

- Resources: `admin.users`, `admin.orgs`, `admin.apps`, `admin.roles`, `admin.groups`.
- Each resource MUST support `.list()`, `.get()`, `.create()`, `.update()`, `.delete()` where applicable.
- All responses MUST be typed Pydantic models.

### SDK-PY-06: Django Integration (MEDIUM)

- The SDK MUST provide a Django authentication backend:

```python
# settings.py
AUTHENTICATION_BACKENDS = ["vaultic.django.VaulticBackend"]

VAULTIC_ISSUER = "https://auth.example.com"
VAULTIC_AUDIENCE = "app_xxxxxxxxxxxx"
```

- The backend MUST validate the `Authorization: Bearer <token>` header.
- The backend MUST create/update a Django `User` on first login (JIT provisioning from token claims).
- Django REST Framework integration: `VaulticAuthentication` class for DRF's `DEFAULT_AUTHENTICATION_CLASSES`.

### SDK-PY-07: Flask Integration (LOW)

- The SDK SHOULD provide a Flask extension:

```python
from vaultic.flask import VaulticFlask

vaultic = VaulticFlask(app, issuer="...", audience="...")

@app.route("/api/protected")
@vaultic.require_auth
def protected():
    return {"user": vaultic.current_user.email}
```

### SDK-PY-08: Error Handling (LOW)

- The SDK MUST raise typed exceptions:
  - `VaulticAuthError` — invalid token, expired, wrong audience
  - `VaulticAPIError` — Admin API errors (includes status code, error code, message)
  - `VaulticNetworkError` — connection failures
- All exceptions MUST inherit from `VaulticError` for catch-all handling.

---

## Package Structure

```
vaultic/
  __init__.py          — Public exports (VaulticAuth, VaulticAdmin)
  auth.py              — Token validation, JWKS caching
  client.py            — HTTP client wrapper (httpx)
  admin.py             — Admin API client
  models.py            — Pydantic models (User, Org, App, Role, etc.)
  errors.py            — Exception hierarchy
  
  fastapi.py           — FastAPI Depends integration
  django.py            — Django auth backend
  flask.py             — Flask extension
  
  _jwks.py             — JWKS fetching and caching internals
  _types.py            — Internal type aliases
```

---

## Out of Scope

- Browser-side OIDC flows (that's `@vaultic/sdk`)
- SAML assertion validation from Python (Vaultic handles SAML; the SDK validates OIDC tokens)
- Webhook signature verification helper — Tier 2 (simple HMAC, could ship separately)
- Async Admin API client — start sync-first, add async in Tier 2
- Rate limiting / retry logic in the SDK — Tier 2

---

## Decisions (resolved)

- [x] **Async vs sync:** Built on `httpx` with both `AsyncVaulticClient` and `VaulticClient` (sync). Covers FastAPI/RevForge (async) and Django/Flask/CLI (sync) with a single dependency and identical API surface.
- [x] **Admin API auth:** OAuth2 `client_credentials` as primary, with scoped organization API keys (service account tokens) as a convenience wrapper.
- [x] **Package name:** Reserve and publish as `vaultic` on PyPI (`import vaultic`). Fall back to `vaultic-sdk` only if `vaultic` is already taken.
