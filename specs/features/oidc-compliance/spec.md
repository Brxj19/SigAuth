# Feature: OIDC Compliance Fixes

**Status:** Draft
**Priority:** P0 (Tier 0 — fix before launch)
**Depends on:** Security hardening (SEC-01 CSRF for hosted pages)

## Overview

Vaultic implements OIDC Authorization Code + PKCE but has compliance gaps against the OpenID Connect Core 1.0 specification and related RFCs. These gaps cause interoperability failures with standard OIDC client libraries and prevent passing conformance tests. This spec lists every gap found in the current code and the fix required.

---

## Requirements

### OIDC-01: `prompt` Parameter Support (HIGH)

The `/authorize` endpoint ignores the `prompt` query parameter entirely. Per OIDC Core §3.1.2.1:

- The system MUST support `prompt=login` — force re-authentication even if a browser session exists. Currently, browser SSO auto-completes the flow without asking for credentials.
- The system MUST support `prompt=none` — return an auth code silently if a session exists, or return `error=login_required` without showing UI. This is critical for silent token renewal in SPAs.
- The system MUST support `prompt=consent` — show a consent screen before issuing the code, even if the user previously consented. (Requires OIDC-02.)
- The system SHOULD support `prompt=select_account` — show an account chooser when multiple sessions exist. MAY be deferred to Tier 1.
- If `prompt=none` is specified and the user is not authenticated, the system MUST redirect to the `redirect_uri` with `error=login_required` and the original `state`.
- If `prompt=none` is specified and consent is required but hasn't been given, the system MUST redirect with `error=consent_required`.

### OIDC-02: Consent Screen (HIGH)

There is no consent screen. The authorize flow auto-issues an auth code after login. Per OIDC Core §3.1.2.4:

- The system MUST display a consent screen showing which scopes the application is requesting, before issuing an authorization code — at least on first use of each app by each user.
- The consent screen MUST show:
  - Application name and logo
  - Requested scopes with human-readable descriptions
  - An "Allow" and "Deny" button
- The system MUST store consent records per (user_id, application_id, scopes). If the user has previously consented to the same or fewer scopes for the same app, consent MAY be skipped.
- If the user denies consent, the system MUST redirect to `redirect_uri` with `error=access_denied` and the original `state`.
- A new data table `user_consents` is needed:

```
user_consents
├── id              UUID PK
├── user_id         UUID FK → users (CASCADE)
├── application_id  UUID FK → applications (CASCADE)
├── scopes          TEXT[]
├── granted_at      TIMESTAMPTZ
├── UNIQUE (user_id, application_id)
```

### OIDC-03: Token Revocation Endpoint (HIGH)

There is no RFC 7009 token revocation endpoint. The current `POST /logout` revokes the caller's own token, but there's no standard endpoint for client apps to revoke tokens.

- The system MUST implement `POST /api/v1/revoke` per RFC 7009.
- The endpoint MUST accept `token` (required) and `token_type_hint` (optional: `access_token`, `refresh_token`, `id_token`) as form parameters.
- The endpoint MUST authenticate the client via Basic auth (client_id:client_secret) or form body (client_id + client_secret).
- The endpoint MUST return HTTP 200 on success (even if the token was already invalid — per RFC 7009 §2.2).
- The endpoint MUST revoke the token and all tokens in its family (for refresh tokens).
- The discovery document MUST advertise `revocation_endpoint`.

### OIDC-04: Discovery Document Completeness (MEDIUM)

The `.well-known/openid-configuration` response is missing several required and recommended fields:

- The system MUST add:
  - `revocation_endpoint` (once OIDC-03 is implemented)
  - `introspection_endpoint` → `{issuer}/api/v1/introspect`
  - `token_endpoint_auth_methods_supported` → `["client_secret_basic", "client_secret_post"]`
  - `claims_supported` → `["sub", "email", "email_verified", "name", "given_name", "family_name", "org_id", "roles", "permissions"]`
  - `response_modes_supported` → `["query"]`

- The system SHOULD add:
  - `registration_endpoint` (Tier 3 — dynamic client registration)
  - `prompt_values_supported` → `["none", "login", "consent"]`
  - `acr_values_supported` (once MFA levels are defined)

### OIDC-05: Authorization Code Lifetime (LOW)

- Authorization codes currently expire after 10 minutes. Per OIDC Core §3.1.3.7, codes SHOULD be short-lived. The system SHOULD reduce the lifetime to 5 minutes.
- The system MUST enforce single-use: if a code is presented twice, all tokens issued from that code MUST be revoked. (Partially done — `used_at` is set atomically, but no token revocation on reuse.)

### OIDC-06: `nonce` Validation (LOW)

- The system stores `nonce` from the authorize request and includes it in the ID token. This is correct. ✓
- The system MUST include `nonce` in the ID token ONLY when the authorization request included it (not when it's `None`). Verify this.

### OIDC-07: `at_hash` and `c_hash` Claims (LOW)

Per OIDC Core §3.1.3.6 and §3.3.2.11:
- When an access token is issued alongside an ID token, the ID token SHOULD include the `at_hash` claim (left half of SHA-256 of the access token, base64url-encoded).
- When an authorization code is returned alongside an ID token (hybrid flow, not currently supported), the ID token SHOULD include `c_hash`.
- Since Vaultic only supports the authorization code flow (not hybrid), `c_hash` is not applicable.
- The system SHOULD include `at_hash` in ID tokens when `ACCESS_TOKENS_ENABLED` is true.

### OIDC-08: `sub` Claim Stability (LOW)

- The `sub` claim MUST be stable — it MUST always refer to the same user. Currently `sub` is the user UUID, which is stable. ✓
- The system MUST NOT reuse a `sub` value for a different user, even if the original user is deleted. Since UUIDs are used and soft-delete is in place, this is satisfied. ✓

---

## Out of Scope

- Hybrid flow (response_type=code id_token) — not planned
- Implicit flow (response_type=token) — deprecated by OAuth 2.1
- OIDC Dynamic Client Registration (RFC 7591) — Tier 3
- OIDC Back-Channel Logout — Tier 2
- OIDC Front-Channel Logout — not planned (RP-Initiated Logout is sufficient)
- CIBA (Client-Initiated Backchannel Authentication) — not planned

---

## Decisions (resolved)

- [x] **Consent expiry:** Yes, configurable per org/app with a 1-year default. Immediately invalidated if the app requests new scopes beyond previously granted scopes.
- [x] **First-party apps skip consent:** Yes, via an explicit `is_first_party` boolean flag on `applications` (only settable by org/platform admins, default `false`).
- [x] **OIDC Conformance Suite in CI:** Run on release branches / nightly CI (Dockerized OpenID Foundation suite), not on every PR commit.
