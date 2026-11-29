# Feature: Device Authorization Flow (RFC 8628)

**Status:** Draft
**Priority:** P3 (Tier 3 — scale & differentiation)
**Depends on:** OIDC compliance (Tier 0), Token management

## Overview

The OAuth 2.0 Device Authorization Grant (RFC 8628) enables login on input-constrained devices — smart TVs, CLI tools, IoT devices, CI runners, printers — that can't open a browser or handle redirects. The device shows a URL and a short code; the user visits the URL on their phone/laptop, enters the code, and authenticates. The device polls Vaultic until the user completes the flow.

This is essential for:
- **CLI tools** — `vaultic login` in a terminal
- **CI/CD runners** — authenticate a build server
- **RevForge CLI** — `revforge auth login` using Vaultic
- **IoT / kiosk devices** — any device without a browser

---

## Requirements

### DEV-01: Device Authorization Endpoint (HIGH)

- `POST /api/v1/auth/device` — initiates the device flow.
- Request: `client_id`, `scope` (optional).
- Response:
  ```json
  {
    "device_code": "GmRhmhcxhwAzkoEqiMEg_DnyEysNkuNhszIySk9eS",
    "user_code": "WDJB-MJHT",
    "verification_uri": "https://auth.vaultic.dev/device",
    "verification_uri_complete": "https://auth.vaultic.dev/device?user_code=WDJB-MJHT",
    "expires_in": 900,
    "interval": 5
  }
  ```
- `device_code` — opaque, used by the device to poll for the token.
- `user_code` — human-readable, 8 characters, format `XXXX-XXXX` (letters only, no ambiguous chars like 0/O, 1/I/L).
- `verification_uri` — the URL the user visits on their browser.
- `expires_in` — the device code is valid for 15 minutes.
- `interval` — minimum polling interval in seconds (5 seconds).

### DEV-02: User Verification Page (HIGH)

- `GET /device` — hosted page where the user enters the `user_code`.
- If `user_code` is in the URL (`verification_uri_complete`), pre-fill it.
- Flow:
  1. User enters the code
  2. System validates the code exists and isn't expired
  3. User logs in (if not already authenticated via browser SSO)
  4. User sees a consent screen: "Allow {app_name} to access your account?"
  5. User approves → the device code is marked as authorized

### DEV-03: Token Polling Endpoint (HIGH)

- The device polls `POST /api/v1/auth/token` with:
  - `grant_type=urn:ietf:params:oauth:grant-type:device_code`
  - `device_code`
  - `client_id`
- Responses:
  - `400 {"error": "authorization_pending"}` — user hasn't authorized yet, keep polling
  - `400 {"error": "slow_down"}` — polling too fast, increase interval by 5 seconds
  - `400 {"error": "expired_token"}` — device code expired, start over
  - `400 {"error": "access_denied"}` — user denied the request
  - `200 {"access_token": "...", "refresh_token": "...", ...}` — success

### DEV-04: Device Code Storage (MEDIUM)

- Device codes MUST be stored in Redis:
  - Key: `device_code:{hash(device_code)}`
  - Value: `{client_id, scopes, user_code, status (pending/authorized/denied), user_id, expires_at}`
  - TTL: 15 minutes
- User codes MUST be stored separately for lookup: `user_code:{code}` → `device_code_hash`.
- Both MUST be single-use (deleted after token issuance or expiry).

### DEV-05: Security (MEDIUM)

- User codes MUST use a character set that avoids confusion: `BCDFGHJKLMNPQRSTVWXYZ` (no vowels to avoid offensive words, no ambiguous chars).
- The user MUST explicitly approve the device (consent screen, not auto-approve).
- The consent screen MUST show the requesting application's name and requested scopes.
- Device codes MUST be rate-limited: 10 device code requests per client_id per 10 minutes.

### DEV-06: CLI Integration Example (LOW)

- The docs MUST include a working example of a CLI that uses the device flow:
  ```
  $ vaultic login
  Visit https://auth.vaultic.dev/device and enter code: WDJB-MJHT
  Waiting for authorization... (press Ctrl+C to cancel)
  ✓ Logged in as alice@acme.com
  ```
- The example SHOULD auto-open the browser when possible.

---

## Out of Scope

- QR code display on the device (alternative to typing the code) — nice-to-have, Tier 3+
- Device management (list/revoke authorized devices) — Tier 3+
- Device-bound tokens (tokens that can't leave the device) — specialized use case

---

## Decisions (resolved)

- [x] **MFA & token scoping:** Enforce the user's/org's normal MFA during browser verification. Restrict device-flow tokens to the explicit scopes approved on the consent screen (never allow implicit wildcard admin scopes without confirmation).
- [x] **Device code length:** Keep `user_code` fixed at 8 chars (`XXXX-XXXX`, unambiguous uppercase consonants/digits). `device_code` at 256-bit cryptographically random entropy.
- [x] **Max active device codes:** Cap at 5 pending device codes per user + strict IP rate limit on the device authorization endpoint to prevent table exhaustion.
