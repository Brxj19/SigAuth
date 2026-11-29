# Scenarios: Device Authorization Flow

## DEV-01: Device Authorization

### Scenario: CLI initiates device flow
**Given** a CLI tool with `client_id = "revforge-cli"`
**When** `POST /api/v1/auth/device` is called with `client_id` and `scope = "openid profile"`
**Then** the response includes `device_code`, `user_code` (format XXXX-XXXX), `verification_uri`, and `expires_in = 900`

---

## DEV-02: User Verification

### Scenario: User enters code and approves
**Given** a device shows "Enter code WDJB-MJHT at https://auth.vaultic.dev/device"
**When** the user visits the URL and enters `WDJB-MJHT`
**Then** they are shown a login page (or skipped if already logged in via SSO)
**And** after login, they see "Allow RevForge CLI to access your account?"
**And** after clicking "Allow", the device code status changes to `authorized`

### Scenario: User denies the request
**Given** the user enters the code and sees the consent screen
**When** they click "Deny"
**Then** the device code status changes to `denied`
**And** the device's next poll receives `{"error": "access_denied"}`

### Scenario: Pre-filled code from complete URI
**Given** the device shows `verification_uri_complete` with the code in the URL
**When** the user opens the URL
**Then** the code field is pre-filled and they proceed directly to login/consent

---

## DEV-03: Token Polling

### Scenario: Device polls while user authenticates
**Given** a device has a `device_code`
**When** the device polls `POST /token` every 5 seconds
**Then** it receives `{"error": "authorization_pending"}` while the user hasn't approved

### Scenario: User approves, device gets tokens
**Given** the user has approved the device code
**When** the device polls `POST /token`
**Then** it receives `200` with `access_token`, `refresh_token`, `id_token`

### Scenario: Polling too fast triggers slow_down
**Given** a device polls every 2 seconds (interval is 5)
**When** the server detects the fast polling
**Then** it responds with `{"error": "slow_down"}`
**And** the device must increase its interval by 5 seconds

### Scenario: Expired device code
**Given** a device code that was issued 16 minutes ago (TTL = 15 min)
**When** the device polls
**Then** it receives `{"error": "expired_token"}`
**And** the CLI shows "Authorization timed out. Run `vaultic login` again."

---

## DEV-05: Security

### Scenario: User code avoids ambiguous characters
**Given** a user code is generated
**Then** it contains only characters from `BCDFGHJKLMNPQRSTVWXYZ`
**And** no vowels (prevents offensive words)
**And** no 0/O/1/I/L (prevents confusion)

### Scenario: Consent screen shows app details
**Given** the user enters a valid code for "RevForge CLI"
**When** the consent screen renders
**Then** it shows: "RevForge CLI wants to access your account"
**And** lists the requested scopes: "View your profile, View your email"
