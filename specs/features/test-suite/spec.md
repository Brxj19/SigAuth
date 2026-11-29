# Feature: Test Suite

**Status:** Draft
**Priority:** P0 (Tier 0 — fix before launch)
**Depends on:** None (write tests against current code, then update as other Tier 0 work lands)

## Overview

Vaultic has zero tests. No unit tests, no integration tests, no end-to-end tests. No pytest config, no conftest, no fixtures. For an identity provider — where a single bug means compromised auth for every app that trusts it — this is unacceptable. This spec defines the testing strategy, tooling, and minimum coverage targets.

---

## Requirements

### TST-01: Testing Stack

- The backend MUST use `pytest` with `pytest-asyncio` for async test support.
- The backend MUST use `httpx.AsyncClient` with FastAPI's `TestClient` for API integration tests.
- The backend MUST use a real PostgreSQL database for integration tests (no mocks for DB — per process preference).
- The backend MUST use a real Redis instance for integration tests.
- The backend SHOULD use `factory-boy` or simple fixture factories for test data creation.
- The frontend MUST use `vitest` for unit tests and component tests.
- End-to-end tests MUST use `Playwright` for browser-based testing of the hosted auth pages and admin console.

### TST-02: Test Database Management

- Integration tests MUST use a separate PostgreSQL database (`vaultic_test`).
- The test database MUST be created automatically by the test setup if it doesn't exist.
- Each test MUST run inside a transaction that is rolled back after the test completes (no cross-test pollution).
- Alternatively, tests MAY use `CREATE SCHEMA` per test session and drop it after.
- Alembic migrations MUST be applied to the test database before tests run (validates migrations as well as code).
- The system MUST provide a `conftest.py` at `backend/tests/conftest.py` with:
  - `db_session` fixture — async SQLAlchemy session with transaction rollback
  - `client` fixture — `httpx.AsyncClient` wired to the FastAPI app with the test DB
  - `redis_client` fixture — real Redis connection (using a test-specific key prefix or separate DB number)
  - `seed_org` fixture — creates a test organization with admin user
  - `seed_app` fixture — creates a test OIDC application

### TST-03: Test Organization

```
backend/tests/
├── conftest.py                    ← shared fixtures
├── factories.py                   ← test data factories
├── unit/
│   ├── test_crypto_utils.py       ← password hashing, PKCE, HMAC
│   ├── test_jwt_utils.py          ← token signing, verification, JWKS
│   ├── test_password_policy.py    ← validation rules
│   └── test_pagination.py         ← cursor encoding/decoding
├── integration/
│   ├── test_auth_flow.py          ← login, MFA, authorize, token exchange
│   ├── test_signup_flow.py        ← self-serve signup + email verification
│   ├── test_password_reset.py     ← request + confirm
│   ├── test_token_endpoint.py     ← auth_code, refresh, client_credentials
│   ├── test_refresh_rotation.py   ← rotation + reuse detection
│   ├── test_oidc_discovery.py     ← .well-known endpoints
│   ├── test_userinfo.py           ← /userinfo endpoint
│   ├── test_introspect.py         ← /introspect endpoint
│   ├── test_logout.py             ← POST /logout + GET /logout (OIDC)
│   ├── test_users_crud.py         ← user CRUD API
│   ├── test_orgs_crud.py          ← organization CRUD API
│   ├── test_apps_crud.py          ← application CRUD API
│   ├── test_groups_crud.py        ← groups + membership API
│   ├── test_roles_crud.py         ← roles + permissions API
│   ├── test_rbac.py               ← permission resolution, require_permission
│   ├── test_rate_limiting.py      ← rate limiter middleware
│   ├── test_cors.py               ← dynamic CORS middleware
│   └── test_audit_log.py          ← audit event creation + querying
├── e2e/
│   ├── conftest.py                ← Playwright fixtures, browser setup
│   ├── test_login_page.py         ← hosted login page flow
│   ├── test_mfa_flow.py           ← MFA setup + verification via browser
│   ├── test_signup_page.py        ← self-serve signup via browser (if applicable)
│   └── test_admin_console.py      ← admin console smoke test
frontend/tests/
├── unit/
│   └── (component tests with vitest)
└── e2e/
    └── (covered by backend/tests/e2e/ — Playwright tests the full stack)
```

### TST-04: Minimum Coverage Targets

| Layer | Target | Measurement |
|---|---|---|
| Backend unit tests | 90%+ line coverage on `utils/` | `pytest --cov=app.utils` |
| Backend integration tests | Every API endpoint has at least one happy-path and one error-path test | Manual audit |
| Auth flows | 100% of auth flows have integration tests | login, MFA verify, MFA setup, authorize, token exchange (all 3 grant types), refresh rotation, reuse detection, logout (both endpoints), userinfo, introspect |
| RBAC | 100% of permission checks tested | `require_permission` with allowed, denied, cross-tenant, super_admin |
| Overall backend | ≥80% line coverage | `pytest --cov=app` |
| E2E | Golden path for login, MFA, and authorize flow | Playwright |

### TST-05: What to Test First (Priority Order)

1. **Auth flows** — login, token exchange, refresh rotation, reuse detection, logout. If these are broken, nothing works.
2. **RBAC** — permission resolution, require_permission, cross-tenant blocking, super_admin bypass.
3. **Crypto** — password hashing roundtrip, PKCE verify, HMAC token generation/verification, JWT signing/verification.
4. **CRUD endpoints** — users, orgs, apps, groups, roles. Happy path + 401/403/404.
5. **Middleware** — rate limiting, CORS.
6. **E2E** — hosted login page, MFA setup via browser.

### TST-06: CI Integration

- All tests MUST pass before any PR can merge (enforced by CI — see `ci-cd` spec).
- Tests MUST run in under 5 minutes for the full suite (excluding e2e).
- E2E tests MAY run in a separate CI job with a longer timeout.
- Coverage reports MUST be generated on every CI run.

---

## Out of Scope

- Load testing / performance testing — separate concern, Tier 2+
- Security penetration testing — separate process
- Frontend component unit tests — lower priority than backend + e2e
- Mutation testing — nice to have, not required

---

## Decisions (resolved)

- [x] **Test infrastructure:** Use existing Docker Compose services locally and GitHub Actions `services:` in CI (controlled via `TEST_DATABASE_URL` / `TEST_REDIS_URL`). Faster startup, avoids Docker-in-Docker issues.
- [x] **E2E tests:** Docker Compose stack in CI (tests the real built image, migrations, proxy, Redis together), with optional `E2E_BASE_URL` env var so devs can point Playwright at a local `uvicorn`.
