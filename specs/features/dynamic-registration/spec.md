# Feature: Dynamic Client Registration (RFC 7591)

**Status:** Draft
**Priority:** P3 (Tier 3 — scale & differentiation)
**Depends on:** OIDC compliance (Tier 0), Permission model rework (Tier 0)

## Overview

OAuth 2.0 Dynamic Client Registration (RFC 7591) allows client applications to register themselves with Vaultic programmatically, without manual admin intervention. Instead of an admin creating each application in the console, an application sends a registration request to Vaultic and receives a `client_id` and `client_secret`.

This is essential for:
- **Platform builders** who spin up new apps/tenants automatically
- **RevForge** — when a user creates a new project, RevForge auto-registers it as a Vaultic application
- **Multi-service architectures** where microservices need their own client credentials
- **SaaS platforms** that onboard customers programmatically

---

## Requirements

### DCR-01: Registration Endpoint (HIGH)

- `POST /api/v1/auth/register` — registers a new client dynamically.
- Request body (per RFC 7591):
  ```json
  {
    "redirect_uris": ["https://app.example.com/callback"],
    "client_name": "My New App",
    "token_endpoint_auth_method": "client_secret_post",
    "grant_types": ["authorization_code", "refresh_token"],
    "response_types": ["code"],
    "application_type": "web",
    "contacts": ["dev@example.com"]
  }
  ```
- Response (per RFC 7591):
  ```json
  {
    "client_id": "app_xxxxxxxxxxxx",
    "client_secret": "secret_xxxxxxxxxxxx",
    "client_id_issued_at": 1732900000,
    "client_secret_expires_at": 0,
    "redirect_uris": ["https://app.example.com/callback"],
    "client_name": "My New App",
    "registration_access_token": "rat_xxxxxxxxxxxx",
    "registration_client_uri": "https://auth.vaultic.dev/api/v1/auth/register/app_xxxxxxxxxxxx"
  }
  ```

### DCR-02: Client Management Endpoint (HIGH)

- `GET /api/v1/auth/register/{client_id}` — read client configuration (requires `registration_access_token`).
- `PUT /api/v1/auth/register/{client_id}` — update client configuration.
- `DELETE /api/v1/auth/register/{client_id}` — delete the client.
- The `registration_access_token` is a bearer token specific to managing this one client.

### DCR-03: Access Control (CRITICAL)

- Dynamic registration MUST be gated by one of:
  - **Open** — any request can register (suitable for development). NOT the default.
  - **Initial access token** — requires a bearer token issued by an admin. The token authorizes N registrations or is unlimited.
  - **Authenticated** — requires a valid Vaultic access token (the registering user becomes the app owner).
- The system MUST default to requiring an initial access token (not open).
- The admin console MUST allow generating initial access tokens with configurable limits (max registrations, expiry).

### DCR-04: Org Scoping (HIGH)

- Dynamically registered clients MUST be scoped to an organization.
- The org is determined by the initial access token or the authenticated user's org.
- Dynamically registered clients have the same capabilities as manually created ones.

### DCR-05: Metadata Validation (HIGH)

- The system MUST validate all client metadata per RFC 7591:
  - `redirect_uris` — required, valid HTTPS URLs (HTTP only for localhost)
  - `grant_types` — must be from supported set (authorization_code, refresh_token, client_credentials)
  - `response_types` — must be consistent with grant_types
  - `token_endpoint_auth_method` — `client_secret_post`, `client_secret_basic`, or `none` (public clients)
  - `application_type` — `web` or `native`
- Invalid metadata MUST return `400` with `invalid_client_metadata` error code.

### DCR-06: Software Statement (LOW)

- The system SHOULD support software statements (RFC 7591 §2.3): a JWT asserting pre-approved client metadata, signed by a trusted authority.
- This enables automated registration with pre-approved configurations.

---

## Out of Scope

- Dynamic client registration for SAML clients — not an OIDC concern
- Client credential rotation endpoint — Tier 3+
- Automatic client expiry (time-limited registrations) — Tier 3+

---

## Decisions (resolved)

- [x] **Admin console visibility:** Yes, in the Applications list with a `"Dynamic"` badge + filter tab so admins can see and revoke rogue dynamic clients.
- [x] **Per-org limit:** Default cap of 50 per org (configurable by platform admin) + automatic cleanup of unused dynamic clients (no token activity for 90 days).
- [x] **Token expiry:** Yes — 90-day default TTL with a rotation endpoint (`PUT /register/{client_id}` issues a fresh token) and immediate revocation on client deletion.
