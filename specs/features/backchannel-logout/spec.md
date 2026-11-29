# Feature: Back-Channel Logout

**Status:** Draft
**Priority:** P2 (Tier 2 — enterprise ready)
**Depends on:** OIDC compliance (Tier 0), Browser session management, Token revocation

## Overview

OIDC Back-Channel Logout (RFC 7735, OpenID Connect Back-Channel Logout 1.0) allows Vaultic to notify client applications when a user logs out or their session ends. Without it, a user who logs out of Vaultic remains logged into client apps until their access token expires. With back-channel logout, Vaultic sends a Logout Token to each client app's back-channel endpoint, and the app terminates the user's local session immediately.

This is critical for enterprise security: when an employee is offboarded, their sessions must end everywhere, not just in Vaultic.

---

## Requirements

### BCL-01: Logout Token (HIGH)

- When a user logs out of Vaultic (or their session is terminated), the system MUST send a Logout Token to all registered client applications.
- The Logout Token MUST be a signed JWT (RS256, same key as ID tokens) with:
  - `iss` — Vaultic's issuer URL
  - `aud` — the client_id of the receiving application
  - `iat` — issued at time
  - `jti` — unique token ID (for replay prevention)
  - `events` — `{"http://schemas.openid.net/event/backchannel-logout": {}}` (required by spec)
  - `sub` — the user's subject ID (if session-based logout, include `sid` instead)
  - `sid` — the session ID (if the app uses session-based tracking)
- The Logout Token MUST NOT contain a `nonce` claim (per spec, to distinguish from ID tokens).

### BCL-02: Back-Channel Endpoint Delivery (HIGH)

- Vaultic MUST send the Logout Token via `POST` to each client app's `backchannel_logout_uri`.
- The token is sent as `application/x-www-form-urlencoded` with parameter `logout_token=<JWT>`.
- The system MUST wait up to 10 seconds for a response.
- A 200 response means the app acknowledged and will terminate the session.
- Any non-200 response is a failure.
- Delivery MUST be attempted for all registered client apps (fan-out).

### BCL-03: Client Registration (HIGH)

- Applications MUST be able to register a `backchannel_logout_uri` via the admin console and API.
- Applications MUST declare `backchannel_logout_session_required` (bool) — whether Vaultic must include `sid` in the Logout Token.
- The `backchannel_logout_uri` MUST be HTTPS (HTTP allowed only for localhost).
- The discovery document (`/.well-known/openid-configuration`) MUST include:
  - `backchannel_logout_supported: true`
  - `backchannel_logout_session_supported: true`

### BCL-04: Logout Triggers (HIGH)

Back-channel logout MUST be triggered by:

| Event | Scope |
|---|---|
| User clicks logout | All apps the user has tokens for in the current session |
| Admin deactivates user | All apps the user has tokens for across all sessions |
| SCIM deprovisioning | All apps the user has tokens for |
| Session timeout | All apps in the expired session |
| Password change (when "revoke sessions" is on) | All apps across all sessions |

### BCL-05: Retry Policy (MEDIUM)

- Failed deliveries MUST be retried:
  - Attempt 1: immediate
  - Attempt 2: 30 seconds
  - Attempt 3: 2 minutes
- After 3 failed attempts, the delivery is marked as failed and logged.
- Back-channel logout retries are more aggressive than webhooks (security-critical: a missed logout leaves a session open).

### BCL-06: Replay Prevention (MEDIUM)

- Each Logout Token MUST have a unique `jti`.
- Client apps SHOULD cache received `jti` values and reject duplicates.
- The spec recommends `jti` caching for the token's validity period (Vaultic sets `exp = iat + 120 seconds`).

### BCL-07: Front-Channel Logout (LOW)

- The system MAY also support Front-Channel Logout (browser-based, via iframes) as a fallback.
- Front-channel is less reliable (blocked by pop-up blockers, third-party cookie restrictions) but works when back-channel isn't configured.
- If supported, the discovery document includes `frontchannel_logout_supported: true`.

---

## Out of Scope

- RP-Initiated Logout with post_logout_redirect_uri — already implemented (basic redirect)
- Global Logout UI (a page showing all active sessions with per-app logout) — Tier 3
- Logout token encryption (JWE) — not needed for back-channel (server-to-server)

---

## Decisions (resolved)

- [x] **Sync vs async delivery:** Short-timeout best-effort parallel dispatch (2s timeout) + ARQ retry queue for failures. Always revoke Vaultic's own session & refresh tokens synchronously first.
- [x] **Logout Token claims:** Include both `sub` AND `sid` (per OpenID Back-Channel Logout 1.0 §2.4) to maximize relying-party compatibility.
- [x] **Surface failures to admin:** Yes — log every failure to `audit_log` and show recent delivery failures in the Application detail view (with manual retry), since silent failure leaves stale downstream sessions open.
