# Feature: Rebrand SigAuth → Vaultic

**Status:** Draft
**Priority:** P0 (Tier 0 — do before public release)
**Depends on:** None (purely mechanical, no logic changes)

## Overview

The project is currently branded as "SigAuth" by "Sigmoid Analytics". It must be rebranded to "Vaultic" before any public release. This is a find-and-replace operation with no logic changes — but it must be thorough. A single leftover "SigAuth" in a user-facing page, API response, or Docker config breaks the brand.

---

## Requirements

### REB-01: Backend Branding

- `backend/app/branding.py` MUST be updated:
  - `PRODUCT_NAME` → `"Vaultic"`
  - `PRODUCT_TAGLINE` → updated tagline (e.g., "Open-source identity for SaaS builders")
  - `COMPANY_NAME` → TBD (leave as placeholder until company name decided)
  - `DEVELOPER_DOCS_NAME` → `"Vaultic Docs"`
  - `PLATFORM_DESCRIPTION` → `"Vaultic is the open-source identity and access platform."`

- `backend/app/services/browser_session_service.py` MUST rename:
  - `BROWSER_SESSION_COOKIE_NAME` → `"vaultic_sso"` (or `"__Host-vaultic_sso"` if SEC-05a is done concurrently)
  - `BROWSER_SESSION_KEY_PREFIX` → `"vaultic_browser_session"`
  - `BROWSER_SESSION_USER_SET_PREFIX` → `"vaultic_browser_sessions"`

- `backend/app/routers/developer_docs.py` MUST replace all "SigAuth" references in developer documentation strings.

- `backend/alembic.ini` MUST NOT change the database name or connection string — the database can remain `sigauth` for backward compatibility with existing deployments. A rename is optional and can be done in a future migration.

### REB-02: Frontend Branding

- `frontend/src/branding.js` MUST be updated:
  - `PRODUCT_NAME` → `"Vaultic"`
  - `PRODUCT_TAGLINE` → updated tagline
  - `PRODUCT_DESCRIPTION` → updated description

- `frontend/index.html` MUST update:
  - `<title>` → `"Vaultic"`
  - `<meta name="description">` → updated description

- `frontend/src/utils/cloudinaryUpload.js` MUST update the Cloudinary folder from `"sigauth/profile-images"` to `"vaultic/profile-images"`.

- All frontend components that import from `branding.js` automatically get the new name — verify no hardcoded "SigAuth" strings exist in:
  - `frontend/src/pages/UserDetail.jsx`
  - `frontend/src/components/Layout.jsx`
  - `frontend/src/pages/ApplicationNew.jsx`
  - `frontend/src/pages/Settings.jsx`
  - `frontend/src/pages/OrganizationNew.jsx`

### REB-03: Infrastructure

- `infra/docker-compose.yml` MUST rename:
  - Project name: `sigauth` → `vaultic`
  - Container names: `sigauth-*` → `vaultic-*`
  - Service names MAY remain unchanged (postgres, redis, etc.)

- `Makefile` MUST update any references to `sigauth` container names.

- `.env` and `.env.example` MUST update:
  - Database name in `DATABASE_URL`: `sigauth` → `vaultic` (for new deployments)
  - Database user: `sigauth` → `vaultic`

- `backend/alembic.ini` MUST update the connection string to match `.env`.

### REB-04: Hosted Auth Pages

- All HTML rendered by `backend/app/services/auth_page_renderer.py` MUST display "Vaultic" not "SigAuth". Since the renderer uses `PRODUCT_NAME` from `branding.py`, this happens automatically — but verify no hardcoded strings exist.
- The favicon/logo reference MUST be updated if it contains "sigauth" in the path.

### REB-05: Client Applications

- `clients/SigVerse/` and `clients/logistica-delivery/` contain references to SigAuth. These are demo/example client apps.
- Client app references SHOULD be updated but are lower priority than the core platform.
- The client apps SHOULD be renamed or reorganized under an `examples/` directory.

### REB-06: Documentation

- `README.md` MUST be rewritten for Vaultic.
- `RUNBOOK.md` MUST replace all SigAuth references.
- `doc/APP_INTEGRATION_GUIDE.md` MUST replace all SigAuth references.

### REB-07: Git History

- The repository name on disk is currently `SigAuth/`. This SHOULD be renamed to `vaultic/` but is a filesystem operation the developer handles.
- The git remote (if published) SHOULD be renamed. This is a GitHub/hosting operation, not a code change.
- The rebrand MUST be a single commit for clean git history.

---

## Out of Scope

- Logo design / visual brand identity — separate design task
- Domain name registration — business operation
- npm package naming (`@vaultic/`) — done when SDKs are built (Tier 1)
- PyPI package naming (`vaultic-python`) — done when SDKs are built (Tier 1)
- Company name decision — deferred

---

## Decisions (resolved)

- [x] **Database name:** Default to `vaultic` for fresh installs; read DB name solely from `DATABASE_URL`. Document keeping `sigauth` as valid for existing deployments (no forced DB rename migration).
- [x] **Redis key namespacing:** Yes — namespace every single key under `vaultic:` (`vaultic:session:`, `vaultic:rate_limit:`, `vaultic:auth_state:`, `vaultic:mfa_challenge:`, `vaultic:perms:`). Essential for self-hosters sharing a Redis instance.
