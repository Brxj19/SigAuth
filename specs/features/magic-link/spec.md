# Feature: Magic Link (Passwordless Email Login)

**Status:** Draft
**Priority:** P3 (Tier 3 — scale & differentiation)
**Depends on:** Email templates (Tier 1), Security hardening (Tier 0), Observability (OBS-01)

## Overview

Magic links let users log in by clicking a link sent to their email — no password needed. The user enters their email, receives a link, clicks it, and they're in. This is popular with developer tools (Slack, Notion, Linear) and consumer apps where password friction hurts conversion.

Magic links complement passwords and passkeys as a third primary authentication method. They're especially useful for:
- First-time users who haven't set a password yet
- Users who forgot their password (magic link is faster than password reset)
- Low-security apps where passwords are overkill

---

## Requirements

### ML-01: Magic Link Generation (HIGH)

- When a user requests a magic link, the system MUST:
  1. Generate a cryptographically random token (32 bytes, URL-safe base64)
  2. Store `{token_hash, email, org_id, client_id, redirect_uri, code_challenge, nonce, expires_at}` in Redis (not the database — ephemeral)
  3. Send an email with the magic link: `{ISSUER_URL}/auth/magic/{token}`
- The token MUST expire in 10 minutes.
- The token MUST be single-use (deleted from Redis after verification).
- The stored value is the SHA-256 hash of the token (the plaintext is in the email, not in Redis).

### ML-02: Magic Link Verification (HIGH)

- When the user clicks the link:
  1. Hash the token from the URL, look up in Redis
  2. Validate: not expired, not already used
  3. Create or find the user by email in the org
  4. If the user doesn't exist and the org allows self-signup → create them (JIT)
  5. Issue an OIDC authorization code and redirect to the client's `redirect_uri`
- The verification flow MUST respect the same OIDC parameters as the normal authorize flow (code_challenge, state, nonce).

### ML-03: Rate Limiting (HIGH)

- Magic link requests MUST be rate-limited:
  - 3 per email per 10 minutes
  - 10 per email per hour
  - 100 per org per hour
- Exceeding the limit MUST return the same response as success (prevent enumeration).
- Rate limits use Redis counters.

### ML-04: Security Considerations (HIGH)

- Magic links MUST be HTTPS URLs only.
- The token MUST be in the URL path (not query string) to avoid leaking via Referer headers.
- After clicking the link, the user MUST be redirected away from the magic link URL immediately (don't leave the token in the browser history).
- The system MUST bind the magic link to the original OIDC flow (code_challenge, redirect_uri) to prevent token theft.
- The system MUST log magic link generation and verification events.

### ML-05: User Experience (MEDIUM)

- After requesting a magic link, the hosted page MUST show: "Check your email for a login link."
- The page SHOULD offer a "Resend" button (respects rate limits).
- The page SHOULD show the user's email with the domain highlighted: "We sent a link to alice@**acme.com**".
- The email MUST include: "If you didn't request this, you can safely ignore this email."

### ML-06: Per-Org Configuration (MEDIUM)

- Magic link login MUST be configurable per org:
  - `magic_link_enabled` — toggle on/off (default: off)
  - `magic_link_ttl_minutes` — token lifetime (default: 10, range: 5–30)
  - `magic_link_allow_signup` — whether clicking a magic link creates a new user (default: false)
- Configuration via org policies API.

---

## Out of Scope

- Magic link for account actions (email change, MFA setup) — already covered by existing email tokens
- SMS-based magic links — that's the SMS auth feature
- Magic link as MFA — it's a primary auth method only
- Deeplink for mobile apps (custom URL scheme) — Tier 3+

---

## Decisions (resolved)

- [x] **Token storage:** Database (`magic_link_tokens`, hashed with SHA-256, short TTL 10–15 min, single-use `used_at`) + purge job. Survives Redis restarts and integrates cleanly with transactional audit trails.
- [x] **Auto-poll for cross-tab completion:** Only as opt-in UX tied to a same-browser session nonce (never cross-device unauthenticated polling) — otherwise enables session fixation. Prefer the 6-digit OTP code for cross-device flows.
- [x] **Magic code alternative:** Yes — include a 6-digit OTP code in the same email (rate-limited to 5 attempts, short TTL). Solves cross-device login and corporate email link-scanners (SafeLinks/Proofpoint) that pre-fetch and consume magic links.
