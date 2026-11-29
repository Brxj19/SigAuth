# Feature: User Import / Export

**Status:** Draft
**Priority:** P2 (Tier 2 — enterprise ready)
**Depends on:** Data model rework, Permission model rework, Observability (OBS-01)

## Overview

When a customer migrates to Vaultic from another identity provider (Auth0, Firebase Auth, Cognito, Keycloak, or a home-grown system), they need to bring their users along. Without import, every user must re-register — that's a migration killer. Export is the complementary feature: customers need to know they can leave. No lock-in is core to Vaultic's open-source promise.

---

## Requirements

### IMP-01: CSV Import (HIGH)

- Org admins MUST be able to import users via CSV upload.
- Required columns: `email`. Optional: `first_name`, `last_name`, `is_active`, `groups` (comma-separated group names), `roles` (comma-separated role names).
- The system MUST validate the CSV before processing:
  - Valid email format for every row
  - No duplicate emails within the file
  - Referenced groups and roles exist in the org
- Import MUST be idempotent: re-importing the same CSV updates existing users (matched by email) rather than creating duplicates.
- The system MUST return a summary: created count, updated count, skipped count, error count with row-level error details.

### IMP-02: Password Import (HIGH)

- The system MUST support importing pre-hashed passwords so users don't have to reset.
- Supported hash formats:
  - `bcrypt` — stored directly (Vaultic already uses bcrypt)
  - `argon2` — stored and verified via argon2-cffi (needs library)
  - `sha256_salted` — common in legacy systems; format: `sha256:{salt}:{hash}`
  - `plaintext` — hashed to bcrypt on import (for dev/testing only, warn loudly)
- The CSV column is `password_hash` with format prefix: `bcrypt:$2b$12$...`, `argon2:$argon2id$...`, etc.
- If no `password_hash` column is present, users are imported with `password_hash = NULL` (must set password on first login).

### IMP-03: Bulk Import API (MEDIUM)

- `POST /api/v1/admin/orgs/{org_id}/users/import` — accepts CSV or JSON body.
- JSON format: array of user objects (same fields as CSV columns).
- Maximum: 10,000 users per import request.
- Imports over 1,000 users MUST be processed asynchronously (return a job ID, poll for status).
- `GET /api/v1/admin/orgs/{org_id}/users/import/{job_id}` — returns job status and results.

### IMP-04: Provider-Specific Import (MEDIUM)

- The system SHOULD provide import adapters for common providers:
  - **Auth0**: JSON export format (`users.json` from Auth0 Management API)
  - **Firebase Auth**: JSON export from Firebase Admin SDK
  - **Keycloak**: JSON realm export format
- Each adapter maps the provider's schema to Vaultic's import format.
- Adapters are best-effort convenience — CSV is the guaranteed universal format.

### IMP-05: CSV Export (HIGH)

- Org admins MUST be able to export all users in their org as CSV.
- Exported columns: `email`, `first_name`, `last_name`, `is_active`, `created_at`, `last_login_at`, `mfa_enabled`, `groups`, `roles`.
- The export MUST NOT include password hashes (security: exports may be shared).
- Exports over 10,000 users MUST be streamed (not buffered in memory).
- `GET /api/v1/admin/orgs/{org_id}/users/export?format=csv` — returns CSV file.

### IMP-06: JSON Export (MEDIUM)

- `GET /api/v1/admin/orgs/{org_id}/users/export?format=json` — returns JSON array.
- JSON export includes the same fields as CSV plus `id` (UUID) and `metadata`.
- JSON export is paginated for large orgs (not a single response).

### IMP-07: Import Audit (MEDIUM)

- Every import MUST be logged in the audit log with: who triggered it, how many users affected, source (CSV/API/provider), job ID.
- Individual user creates/updates from import MUST also be audited (same as manual user creation).

---

## Out of Scope

- Real-time sync (ongoing import from another provider) — that's SCIM
- Password migration via "login-time rehash" (verify old hash, replace with bcrypt on first login) — Tier 3
- Group import (import groups and their memberships from another provider) — Tier 3
- Application and role import — Tier 3

---

## Decisions (resolved)

- [x] **Large imports:** ARQ background job (`POST /import` returns `202` + `job_id`, poll status + downloadable per-row error CSV). Avoids HTTP timeouts and memory spikes on 10K+ imports.
- [x] **Upload format:** Multipart `multipart/form-data` file upload (strict max file size, e.g., 10MB). Base64 bloats payloads by 33% and buffers the entire file in JSON memory.
- [x] **Export format:** Support both explicitly — `format=json` (nested `groups` and `roles` arrays, lossless) and `format=csv` (semicolon-delimited `groups` / `roles` columns with CSV formula-injection escaping).
