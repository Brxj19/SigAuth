# Feature: Passkeys / WebAuthn

**Status:** Draft
**Priority:** P1 (Tier 1 — market entry)
**Depends on:** Data model rework (`user_mfa_methods` table), Hosted pages (HP-01 template engine)

## Overview

Passkeys (WebAuthn/FIDO2) are phishing-resistant, passwordless credentials backed by device biometrics or security keys. Passkey adoption surged 412% in 2025, Chrome/Edge/Safari/Firefox all support WebAuthn Level 2, yet Firebase Auth still has no native support. Shipping with production-ready passkeys makes Vaultic stand out against most established providers who are still retrofitting it.

Vaultic supports passkeys in two modes:
1. **As MFA** — passkey replaces TOTP as a second factor after password entry.
2. **As primary auth** — passkey replaces password entirely (passwordless login).

---

## Requirements

### PK-01: WebAuthn Registration (HIGH)

- The system MUST implement the WebAuthn Registration ceremony (navigator.credentials.create).
- Registration MUST generate a challenge, send it to the browser, receive the attestation response, and validate it.
- The system MUST store the credential in the `user_mfa_methods` table with:
  - `method_type = 'webauthn'`
  - `secret` = credential public key (COSE-encoded, stored as base64)
  - `metadata` = JSON with: `credential_id`, `aaguid`, `sign_count`, `transports` (usb, ble, nfc, internal), `device_name` (user-provided label), `backed_up` (synced passkey flag)
- The system MUST support multiple passkeys per user (phone + laptop + security key).
- Attestation verification SHOULD be `none` or `indirect` (don't require specific hardware vendors).

### PK-02: WebAuthn Authentication (HIGH)

- The system MUST implement the WebAuthn Authentication ceremony (navigator.credentials.get).
- Authentication MUST generate a challenge, send allowed credential IDs, receive the assertion response, and validate signature + sign count.
- The system MUST increment and verify the `sign_count` to detect cloned credentials.
- The system MUST support both "platform" authenticators (fingerprint, Face ID) and "cross-platform" authenticators (USB security keys).

### PK-03: Passkey as MFA (HIGH)

- When a user has a passkey registered AND the org enforces MFA, the system MUST offer passkey as an MFA option alongside TOTP.
- After password verification, the hosted MFA page MUST show a "Use your passkey" option that triggers `navigator.credentials.get`.
- If the user has both TOTP and passkey registered, they MUST be able to choose which to use.

### PK-04: Passkey as Primary Auth (Passwordless) (MEDIUM)

- The system SHOULD support passwordless login: the user enters their email, the system sends a WebAuthn challenge, and the user authenticates with their passkey. No password needed.
- This flow requires `password_hash` to be nullable on the users table (done in data model rework).
- The hosted login page MUST show a "Sign in with passkey" button that triggers a conditional UI (`mediation: 'conditional'`) or a username-first flow.
- Passwordless mode MUST be configurable per org (some orgs may require password + passkey).

### PK-05: Discoverable Credentials (MEDIUM)

- The system SHOULD support discoverable credentials (resident keys) that allow login without entering an email first.
- The login page MUST support WebAuthn conditional UI (`mediation: 'conditional'` with `autocomplete="webauthn"` on the email field) so the browser can suggest a passkey.
- If the browser does not support conditional UI, fall back to the email-first + passkey flow.

### PK-06: Passkey Management (MEDIUM)

- Users MUST be able to view their registered passkeys (device name, type, last used, created date).
- Users MUST be able to rename a passkey (change the device_name label).
- Users MUST be able to delete a passkey.
- Deleting the last passkey MUST be blocked if the user has no password and no other auth method.
- Registering and deleting passkeys MUST be audited.

### PK-07: Relying Party Configuration (LOW)

- The Relying Party ID MUST be configurable via settings (`RP_ID`, defaults to the hostname of `ISSUER_URL`).
- The RP Name MUST be the product name ("Vaultic").
- The RP ID determines which domains can use the credential. For custom domains (Tier 2), the RP ID must match.

### PK-08: Library Choice (LOW)

- The system MUST use `py_webauthn` (the standard Python WebAuthn library) for all registration/authentication ceremony validation.
- The frontend MUST use the native `navigator.credentials` API (no third-party JS library needed for WebAuthn).

---

## API

### POST /api/v1/me/passkeys/register/begin
Returns WebAuthn registration options (challenge, RP info, user info, excluded credentials).

### POST /api/v1/me/passkeys/register/complete
Receives the attestation response, validates, stores the credential.

### POST /api/v1/auth/passkey/authenticate/begin
Returns WebAuthn authentication options (challenge, allowed credentials).

### POST /api/v1/auth/passkey/authenticate/complete
Receives the assertion response, validates, issues auth tokens.

### GET /api/v1/me/passkeys
List the current user's registered passkeys.

### DELETE /api/v1/me/passkeys/{credential_id}
Remove a registered passkey.

---

## Out of Scope

- Attestation verification against FIDO metadata (restricting to specific hardware) — not needed
- Enterprise attestation — Tier 3
- Cross-origin passkeys — requires careful RP ID configuration, Tier 2
- Passkeys for admin console (the admin console uses its own auth) — Tier 2

---

## Decisions (resolved)

- [x] **Re-auth for passkey registration:** Yes — require recent authentication (within last 5 minutes, otherwise prompt for password or existing MFA/passkey) to block session-hijack persistence.
- [x] **Synced vs device-bound passkeys:** Allow both by default. Store `backup_eligible` / `backup_state` + `aaguid` in `user_mfa_methods.metadata`. Expose an org security policy toggle (`require_device_bound_passkeys`) for regulated enterprises.
- [x] **`amr` claim:** Yes, follow RFC 8176 — emit `["hwk", "user"]` for device-bound/hardware keys and `["swk", "user"]` for synced passkeys (`backup_state=true`), plus `"mfa"` when user verification (`uv=true`) was performed.
