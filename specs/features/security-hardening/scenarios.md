# Scenarios: Security Hardening

## SEC-01: CSRF Protection

### Scenario: Valid CSRF token on form submission
**Given** a user is on the hosted login page with a valid CSRF token in the form
**When** the user submits the login form
**Then** the server validates the CSRF token and processes the login normally

### Scenario: Missing CSRF token on form submission
**Given** an attacker crafts a page that submits a form to `POST /authorize/submit` without a CSRF token
**When** the form is submitted
**Then** the server responds with HTTP 403 and error `"csrf_validation_failed"`
**And** no authorization code is generated

### Scenario: Invalid CSRF token on form submission
**Given** an attacker submits a form with a guessed/invalid CSRF token
**When** the form is submitted
**Then** the server responds with HTTP 403 and error `"csrf_validation_failed"`

### Scenario: CSRF token from different session
**Given** user A has a CSRF token from their session
**When** user A's CSRF token is used in a form submitted from user B's session
**Then** the server responds with HTTP 403

### Scenario: JSON API endpoints are CSRF-exempt
**Given** an API request with a valid `Authorization: Bearer` header and no CSRF token
**When** the request is made to any JSON API endpoint
**Then** the request is processed normally (no CSRF check)

---

## SEC-02: HTTP Security Headers

### Scenario: Security headers present on all responses
**Given** the server is running
**When** any HTTP request is made
**Then** the response includes `X-Content-Type-Options: nosniff`
**And** the response includes `X-Frame-Options: DENY`
**And** the response includes `Referrer-Policy: strict-origin-when-cross-origin`
**And** the response includes a `Content-Security-Policy` header
**And** the response includes `Permissions-Policy: camera=(), microphone=(), geolocation=()`

### Scenario: HSTS set only over HTTPS
**Given** `ISSUER_URL` starts with `https://`
**When** any HTTP request is made
**Then** the response includes `Strict-Transport-Security: max-age=31536000; includeSubDomains`

### Scenario: HSTS not set over HTTP
**Given** `ISSUER_URL` starts with `http://`
**When** any HTTP request is made
**Then** the response does NOT include a `Strict-Transport-Security` header

### Scenario: Cache-Control on auth endpoints
**Given** a request to `POST /api/v1/token`
**When** the response is returned
**Then** the response includes `Cache-Control: no-store`

---

## SEC-03: User Enumeration Prevention

### Scenario: Password reset with existing email
**Given** an account exists with email `alice@example.com`
**When** `POST /password-reset/request` is called with email `alice@example.com`
**Then** the server responds with HTTP 200 and message `"If an account exists, a reset link has been sent."`
**And** a reset email is sent

### Scenario: Password reset with non-existent email
**Given** no account exists with email `nobody@example.com`
**When** `POST /password-reset/request` is called with email `nobody@example.com`
**Then** the server responds with HTTP 200 and the same message `"If an account exists, a reset link has been sent."`
**And** no email is sent
**And** response time is within 50ms of the existing-email case

### Scenario: Timing consistency on login
**Given** no account exists with email `nobody@example.com`
**When** `POST /login` is called with that email
**Then** a dummy bcrypt comparison is performed
**And** the response time is within 50ms of a wrong-password attempt for a real account

---

## SEC-04: Rate Limiting

### Scenario: Signup rate limit exceeded
**Given** an IP has made 5 requests to `POST /signup/organization` in the last 60 seconds
**When** a 6th request arrives from the same IP
**Then** the server responds with HTTP 429
**And** the response includes a `Retry-After` header

### Scenario: Password reset rate limit
**Given** an IP has made 5 requests to `POST /password-reset/request` in the last 60 seconds
**When** a 6th request arrives
**Then** the server responds with HTTP 429

### Scenario: MFA brute force prevention
**Given** an IP has made 10 MFA verification requests in the last 60 seconds
**When** an 11th request arrives
**Then** the server responds with HTTP 429

### Scenario: Global fallback rate limit
**Given** an IP has made 200 requests to various API endpoints in the last 60 seconds
**When** a 201st request arrives
**Then** the server responds with HTTP 429

### Scenario: Rate limit headers present
**Given** a rate-limited endpoint
**When** a request is made within the limit
**Then** the response includes `X-RateLimit-Limit`, `X-RateLimit-Remaining`, and `X-RateLimit-Reset` headers

---

## SEC-05: Session Security

### Scenario: Absolute session timeout
**Given** a browser session was created 12 hours ago
**And** the user has been active (the session TTL was refreshed)
**When** the user makes a request
**Then** the session is expired
**And** the user must re-authenticate

### Scenario: Session cookie uses __Host- prefix over HTTPS
**Given** `ISSUER_URL` starts with `https://`
**When** a browser session cookie is set
**Then** the cookie name is `__Host-vaultic_sso`
**And** the cookie has `Secure`, `Path=/`, and no `Domain` attribute

### Scenario: Concurrent session limit
**Given** a user already has 5 active browser sessions
**When** the user logs in from a new device (6th session)
**Then** the oldest session is revoked
**And** the new session is created

---

## SEC-06: Auth State Validation

### Scenario: Auth code expires after 5 minutes
**Given** an authorization code was issued
**When** the client tries to exchange it after 5 minutes
**Then** the token endpoint responds with `invalid_grant` error

---

## SEC-07: Error Information Leakage

### Scenario: JWT error message is generic
**Given** a request with a malformed JWT
**When** the server rejects it
**Then** the error response says `"Invalid token"` — not the internal exception message

### Scenario: API docs disabled in production
**Given** `ENVIRONMENT` is `"production"`
**When** a request is made to `/api/docs` or `/api/redoc`
**Then** the server responds with HTTP 404

---

## SEC-08: Password Policy

### Scenario: Breached password rejected
**Given** a user tries to set a password that appears in the HaveIBeenPwned database
**When** the password is validated
**Then** the system rejects it with error `"This password has appeared in a data breach. Choose a different password."`

### Scenario: Long password pre-hashed
**Given** a user sets a password that is 100 characters long
**When** the password is hashed
**Then** the system pre-hashes with SHA-256 before bcrypt (to avoid bcrypt's 72-byte truncation)
**And** verification still works correctly

---

## SEC-09: Timing Attack Prevention

### Scenario: Non-existent email takes same time as wrong password
**Given** account `alice@example.com` exists
**When** login is attempted for non-existent `nobody@example.com`
**Then** the response time is within 50ms of a wrong-password attempt for `alice@example.com`
(Measured over 100 iterations to account for variance)

---

## SEC-10: Sensitive Data Handling

### Scenario: Default admin secret rejected in production
**Given** `ENVIRONMENT` is `"production"` and `ADMIN_SECRET` is `"changeme_admin_secret!"`
**When** the application starts
**Then** the application refuses to start with an explicit error message

### Scenario: Signup verification does not store plaintext password
**Given** a user starts self-serve signup
**When** the verification challenge is stored in Redis
**Then** the `admin_password` field contains a bcrypt hash, not the plaintext password

### Scenario: Password hash not in API responses
**Given** a request to any user-related API endpoint
**When** the response includes user data
**Then** the response does NOT contain `password_hash`, `mfa_secret`, or `mfa_recovery_codes`
