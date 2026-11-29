# Scenarios: Magic Link

## ML-01: Generation

### Scenario: User requests a magic link
**Given** a user enters `alice@acme.com` on the login page and clicks "Send magic link"
**When** the system processes the request
**Then** a token is generated, hashed, and stored in Redis with TTL = 10 minutes
**And** an email is sent with a link: `https://auth.vaultic.dev/auth/magic/{token}`
**And** the page shows "Check your email for a login link"

### Scenario: Non-existent email gets the same response
**Given** `nobody@acme.com` doesn't exist in the system
**When** they request a magic link
**Then** the page shows the same "Check your email" message (no enumeration)
**And** no email is sent (or a "someone tried to log in" notification if the org chooses)

---

## ML-02: Verification

### Scenario: Valid magic link authenticates the user
**Given** Alice clicks the magic link within 10 minutes
**When** the system verifies the token
**Then** Alice is authenticated
**And** an OIDC auth code is issued with the original flow parameters
**And** Alice is redirected to the client app
**And** the token is deleted from Redis (single-use)

### Scenario: Expired magic link is rejected
**Given** Alice clicks the magic link after 11 minutes
**When** the system looks up the token hash in Redis
**Then** the key has expired (TTL passed)
**And** Alice sees "This link has expired. Request a new one."

### Scenario: Already-used magic link is rejected
**Given** Alice already clicked the magic link once (successfully)
**When** she clicks it again (or someone replays it)
**Then** the token is not found in Redis (deleted after first use)
**And** the page shows "This link has already been used."

### Scenario: Magic link creates new user when allowed
**Given** org X has `magic_link_allow_signup = true`
**And** `newuser@acme.com` doesn't exist
**When** they click a valid magic link
**Then** a new user is created in org X with `password_hash = NULL`
**And** they are authenticated

---

## ML-03: Rate Limiting

### Scenario: Fourth request in 10 minutes is silently dropped
**Given** `alice@acme.com` has requested 3 magic links in the last 10 minutes
**When** a fourth request is made
**Then** the page shows the same success message (no enumeration)
**And** no email is sent
**And** a rate limit event is logged

---

## ML-04: Security

### Scenario: Magic link bound to original OIDC flow
**Given** a magic link was generated during an OIDC flow with `code_challenge = "abc123"`
**When** the magic link is clicked
**Then** the auth code issued is bound to `code_challenge = "abc123"`
**And** only the original client app can exchange it (PKCE verification)

### Scenario: Token in path, not query string
**Given** a magic link is generated
**Then** the URL is `https://auth.vaultic.dev/auth/magic/TOKEN_HERE` (path)
**And** NOT `https://auth.vaultic.dev/auth/magic?token=TOKEN_HERE` (query)
