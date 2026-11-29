# Feature: Security Hardening

**Status:** Draft
**Priority:** P0 (Tier 0 — fix before launch)
**Depends on:** None (this comes first)

## Overview

Vaultic is an identity provider — if the IdP itself has security holes, every application that trusts it is compromised. This spec covers the security gaps that exist in the current codebase: missing CSRF protection, missing HTTP security headers, incomplete rate limiting, user enumeration leaks, weak session handling, and insecure defaults. These MUST be fixed before any new features are added.

---

## Audit of Current State

### What exists (and is good)
- bcrypt-12 password hashing via passlib ✓
- PKCE (S256) for SPA/native apps ✓
- RS256 JWT signing ✓
- HMAC-SHA256 for email verification tokens ✓
- Atomic auth code consumption (prevents replay) ✓
- Refresh token rotation with reuse detection ✓
- Account lockout after failed logins (Redis counter) ✓
- Browser session cookies: `HttpOnly`, `Secure` (when HTTPS), `SameSite=Lax` ✓
- Audit logging on auth events ✓
- Dynamic CORS from registered redirect URIs ✓

### What is broken or missing
See requirements below.

---

## Requirements

### SEC-01: CSRF Protection on State-Changing Endpoints (CRITICAL)

The authorize flow uses HTML forms (`POST /authorize/submit`, `POST /authorize/mfa-submit`) but has **no CSRF token**. An attacker can craft a page that submits a form to Vaultic's authorize endpoint, stealing an authorization code on behalf of a logged-in user.

- The system MUST generate a CSRF token and embed it in every HTML form rendered by the hosted auth pages.
- The system MUST validate the CSRF token on every POST that accepts form data (`/authorize/submit`, `/authorize/mfa-submit`, `/authorize/backup-codes-submit`).
- The CSRF token MUST be tied to the browser session (stored in Redis alongside the session, or derived from a per-session secret via HMAC).
- The CSRF token MUST NOT be the session ID itself.
- The system SHOULD use the double-submit cookie pattern: set a `__Host-csrf` cookie (`Secure; HttpOnly; SameSite=Strict; Path=/`) and require the form to submit the same value in a hidden field. The server compares the two.
- The system MUST reject form submissions with a missing or mismatched CSRF token with HTTP 403 and an error message.
- JSON API endpoints (which require `Authorization: Bearer` header) are exempt from CSRF — the header requirement is itself CSRF protection.

### SEC-02: HTTP Security Headers (HIGH)

The backend returns no security headers. Every response from Vaultic MUST include:

| Header | Value | Why |
|---|---|---|
| `Strict-Transport-Security` | `max-age=31536000; includeSubDomains` | Force HTTPS. Only set when `ISSUER_URL` starts with `https://`. |
| `X-Content-Type-Options` | `nosniff` | Prevent MIME type sniffing. |
| `X-Frame-Options` | `DENY` | Prevent clickjacking. IdP login pages MUST NOT be framed. |
| `Content-Security-Policy` | `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; form-action 'self'` | Restrict resource loading. `unsafe-inline` for styles only (Tailwind). `frame-ancestors 'none'` reinforces X-Frame-Options. `form-action 'self'` prevents form hijacking. |
| `Referrer-Policy` | `strict-origin-when-cross-origin` | Don't leak full URLs in Referer headers. |
| `Cache-Control` | `no-store` (on auth endpoints only) | Prevent caching of tokens, auth pages, user data. |
| `Permissions-Policy` | `camera=(), microphone=(), geolocation=()` | Deny access to device APIs not needed by an IdP. |

- The system MUST implement these as a single `SecurityHeadersMiddleware` added before all other middleware.
- The CSP MUST be configurable via settings for self-hosted deployments that need to relax it (e.g., custom CSS domains for org branding).
- The system MUST set `Cache-Control: no-store` on all endpoints under `/api/v1/` that return user data or tokens.
- The system SHOULD NOT set HSTS when `ISSUER_URL` is `http://` (local development).

### SEC-03: User Enumeration Prevention (HIGH)

Multiple endpoints leak whether an email exists:

#### SEC-03a: Password reset endpoint
`POST /password-reset/request` returns `404` with `"email_not_found"` when the email doesn't exist, and `200` when it does. This lets an attacker enumerate valid emails.

- The system MUST return the same HTTP 200 response with the same message regardless of whether the email exists.
- The system MUST still send the reset email only when the account exists (no observable timing difference — use constant-time response).
- The system SHOULD log the attempt in audit_log regardless (attempted_email, ip_address).

#### SEC-03b: Signup endpoint
`POST /signup/organization` returns `409 email_already_registered` when the email exists. This is a harder case because legitimate users need to know their email is taken.

- The system SHOULD rate-limit the signup endpoint more aggressively (5 requests per IP per minute) to make enumeration impractical.
- The system MAY return a generic message and send an email to the existing address saying "someone tried to create an account with your email" instead of revealing it in the HTTP response. This is the gold standard but adds UX friction.

#### SEC-03c: Login endpoint
`POST /login` returns `401 invalid_credentials` for both wrong email and wrong password — this is correct. No change needed.

### SEC-04: Rate Limiting Gaps (HIGH)

The current rate limiter covers only 3 paths: `/api/v1/login`, `/api/v1/token`, `/api/v1/authorize/submit`.

- The system MUST rate-limit the following additional endpoints:

| Endpoint | Key | Limit | Window |
|---|---|---|---|
| `POST /signup/organization` | IP | 5 | 60s |
| `POST /signup/organization/verify-email-otp` | IP | 10 | 60s |
| `POST /signup/organization/resend-email-otp` | IP | 3 | 60s |
| `POST /password-reset/request` | IP | 5 | 60s |
| `POST /password-reset/confirm` | IP | 10 | 60s |
| `POST /login/mfa/verify` | IP | 10 | 60s |
| `POST /authorize/mfa-submit` | IP | 10 | 60s |
| `POST /introspect` | client_id | 200 | 60s |
| `GET /userinfo` | user_id | 60 | 60s |

- The system MUST fix the `client_id` key extraction bug: the current rate limiter falls back to IP for the `/token` endpoint because it can't read the form body in middleware. This MUST be fixed by either:
  - Reading the first form field from the body in middleware (with size limit), or
  - Moving token endpoint rate limiting to a FastAPI dependency (not middleware)

- The system SHOULD add a global fallback rate limit for all API endpoints: 200 requests per IP per 60 seconds.
- The system MUST return `Retry-After` header on all 429 responses (already done ✓).
- The system SHOULD add `X-RateLimit-Limit`, `X-RateLimit-Remaining`, and `X-RateLimit-Reset` headers to all rate-limited responses.

### SEC-05: Session Security Hardening (MEDIUM)

#### SEC-05a: Session cookie prefix
- The system MUST rename the browser session cookie from `sigauth_sso` to `__Host-vaultic_sso` (after rebrand). The `__Host-` prefix enforces `Secure`, `Path=/`, and no `Domain` attribute — browsers reject cookies that violate these constraints, preventing cookie injection.
- When running over HTTP (local dev), the system MUST fall back to `vaultic_sso` (without prefix) since `__Host-` requires HTTPS.

#### SEC-05b: Session binding
- The system SHOULD bind browser sessions to the user-agent. If the user-agent changes between requests, the session SHOULD be invalidated (detects basic session theft).
- The system MAY bind sessions to IP range (first 3 octets for IPv4). This is opt-in via org security policy because mobile users change IPs frequently.

#### SEC-05c: Absolute session timeout
- The system MUST enforce an absolute session lifetime (default: 12 hours, configurable via `org_security_policies.session_lifetime_seconds`). Currently the TTL resets on every touch, so a session can live forever if the user is active.
- The system MUST store `created_at` in the browser session payload and check it on every access. If `now - created_at > max_lifetime`, the session is expired regardless of activity.

#### SEC-05d: Concurrent session limit
- The system SHOULD enforce a maximum number of concurrent browser sessions per user (default: 5). When a new session exceeds the limit, the oldest session is revoked.

### SEC-06: Auth State Validation (MEDIUM)

#### SEC-06a: OIDC `state` parameter
The `state` parameter in the authorize flow is stored in Redis and used to look up auth state. But it's client-provided — there's no server-side validation that it was actually generated by Vaultic.

- The system MUST generate the `state` parameter server-side (or validate that it's a CSRF-safe token) rather than trusting the client's value directly.
- Alternatively, the system MUST generate a server-side session key separate from the client `state`, and use the server key for Redis lookups while passing the client `state` through to the redirect unchanged.

#### SEC-06b: Authorization code entropy
- Auth codes are currently 32-byte hex (64 chars) — this is sufficient. No change needed. ✓

#### SEC-06c: Auth state TTL
- Auth state expires after 600 seconds (10 minutes). This is acceptable. ✓
- Authorization codes expire after 10 minutes. This SHOULD be reduced to 5 minutes per OIDC best practice.

### SEC-07: Error Information Leakage (MEDIUM)

- The system MUST NOT include internal exception messages in HTTP error responses. Currently, some JWTError messages are passed directly to clients: `f"Invalid token: {str(e)}"`. This can leak key IDs, algorithm info, or internal paths.
- Error responses MUST use generic messages: `"Invalid token"`, `"Token expired"`, `"Server error"`.
- Detailed error info MUST only appear in server logs, not HTTP responses.
- The system MUST NOT expose FastAPI's default `/api/docs` and `/api/redoc` in production. These SHOULD be disabled when `ENVIRONMENT != "development"`.

### SEC-08: Password Policy Enforcement (MEDIUM)

The current policy (`validate_password_policy`) is hardcoded and minimal:
- 8+ chars, 1 uppercase, 1 lowercase, 1 digit/special.

- The system MUST read password policy from `org_security_policies` table (once it exists per data model spec).
- The system MUST support configurable minimum length (8-128).
- The system MUST check passwords against a breach dictionary. Use the first 5 chars of SHA-1 hash to query the HaveIBeenPwned Passwords API (k-anonymity model, no full password leaves the server).
- The system SHOULD enforce a maximum password length (128 chars) to prevent bcrypt DoS (bcrypt truncates at 72 bytes; Vaultic should pre-hash with SHA-256 before bcrypt if the input exceeds 72 bytes).
- The system SHOULD NOT use password composition rules (uppercase/special/digit requirements) beyond minimum length + breach check. NIST SP 800-63B recommends against composition rules.

### SEC-09: Timing Attack Prevention (LOW)

- `authenticate_primary_credentials` returns faster for non-existent emails (no bcrypt compare) than for wrong passwords (bcrypt compare takes ~250ms). This leaks whether an email exists.
- The system MUST perform a dummy bcrypt compare when the user is not found, to equalize response times.
- The system MUST use `hmac.compare_digest` for all token/secret comparisons (already done in crypto_utils ✓, but verify it's used everywhere).

### SEC-10: Sensitive Data Handling (LOW)

- `ADMIN_SECRET` defaults to `"changeme_admin_secret!"` in config. The system MUST refuse to start if `ADMIN_SECRET` is a known default value and `ENVIRONMENT` is `"production"`.
- The system MUST NOT log passwords, tokens, or secrets — even at DEBUG level.
- The system MUST NOT return `password_hash`, `mfa_secret`, or `mfa_recovery_codes` in any API response. Verify all Pydantic response models exclude these fields.
- The admin password is stored in plaintext in Redis during the signup verification challenge flow (`_create_self_serve_signup_verification_challenge` stores `admin_password` in the JSON payload). The system MUST hash the password before storing it in Redis and use the hash during account creation, OR store only the bcrypt hash.

---

## Out of Scope

- Web Application Firewall (WAF) — infrastructure concern, not application code
- DDoS protection — handled by reverse proxy (Nginx, Cloudflare)
- Penetration testing — separate process after implementation
- SAML/SCIM security — covered in their own feature specs
- Database encryption at rest — PostgreSQL/infrastructure concern
- Key rotation for JWT signing keys — covered in OIDC compliance spec
- Supply chain security (dependency scanning) — covered in CI/CD spec

---

## Decisions (resolved)

- [x] **CSP reporting:** Support via optional `CSP_REPORT_URI` env var that appends the directive only when configured. Zero complexity by default.
- [x] **Failed login notifications:** Only on lockout or suspicious/new-device threshold, not on every typo. Alerting on every failure enables email-bombing harassment; alerting on lockout gives high-signal security UX.
- [x] **HIBP opt-out for air-gapped:** Yes — `PASSWORD_HIBP_ENABLED=true|false` (k-anonymity SHA-1 prefix API when enabled), graceful fail-open with logged warning on network timeout. Allow air-gapped admins to disable or point to a local mirror URL.
