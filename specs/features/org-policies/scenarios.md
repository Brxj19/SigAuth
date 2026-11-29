# Scenarios: Organization-Level Security Policies

## POL-01: Password Policy

### Scenario: Org enforces 12-character minimum
**Given** org X has `min_length = 12`
**When** a user in org X tries to set password "Short1!"
**Then** the system rejects with "Password must be at least 12 characters"

### Scenario: Password history prevents reuse
**Given** org X has `history_count = 5`
**And** user Alice has changed her password 3 times (passwords A, B, C)
**When** Alice tries to change to password A
**Then** the system rejects with "Cannot reuse a recent password"

### Scenario: Expired password forces change
**Given** org X has `max_age_days = 90`
**And** Alice last changed her password 91 days ago
**When** Alice attempts to log in
**Then** she is redirected to the forced password change page
**And** she cannot access any application until the password is changed

---

## POL-02: MFA Policy

### Scenario: MFA required, user has grace period
**Given** org X just enabled `mfa_required = true` with `grace_period_hours = 72`
**And** user Bob has no MFA configured
**When** Bob logs in within the grace period
**Then** Bob is shown a banner "Your organization requires MFA. Set up MFA within 3 days."
**And** Bob can still access applications

### Scenario: MFA required, grace period expired
**Given** org X has `mfa_required = true` and the grace period has passed
**And** user Bob still has no MFA configured
**When** Bob logs in
**Then** Bob is redirected to the MFA setup page
**And** Bob cannot access any application until MFA is configured

### Scenario: User cannot disable MFA when org requires it
**Given** org X has `mfa_required = true`
**And** user Alice has TOTP configured
**When** Alice tries to disable MFA
**Then** the system rejects with "Your organization requires MFA"

---

## POL-03: Session Policy

### Scenario: Idle timeout terminates session
**Given** org X has `session_idle_timeout_minutes = 30`
**And** Alice has an active session
**When** Alice is inactive for 31 minutes
**Then** her session is terminated
**And** her next request redirects to login

### Scenario: Concurrent session limit exceeded
**Given** org X has `max_concurrent_sessions = 3`
**And** Alice has sessions on her laptop, phone, and tablet
**When** Alice logs in from a fourth device
**Then** the oldest session (laptop) is terminated
**And** the new session is created

---

## POL-04: IP Allowlist

### Scenario: Access from allowed IP succeeds
**Given** org X has IP allowlist `["203.0.113.0/24"]`
**When** a user logs in from IP `203.0.113.42`
**Then** authentication proceeds normally

### Scenario: Access from blocked IP is rejected
**Given** org X has IP allowlist `["203.0.113.0/24"]`
**When** a user logs in from IP `198.51.100.1`
**Then** the system rejects with "Access denied — your IP is not in the allowed range"
**And** the attempt is logged in the audit log

---

## POL-05: Login Restrictions

### Scenario: Email domain restriction
**Given** org X has `allowed_email_domains = ["acme.com"]`
**When** `bob@gmail.com` tries to sign up for org X
**Then** the system rejects with "Only @acme.com email addresses are allowed"

### Scenario: Personal email blocked
**Given** org X has `block_personal_emails = true`
**When** `charlie@gmail.com` tries to sign up
**Then** the system rejects with "Personal email addresses are not allowed"
**And** `charlie@acme.com` would be accepted

---

## POL-06: Policy Merge

### Scenario: Org policy overrides global default
**Given** global default has `min_length = 8`
**And** org X sets `min_length = 14`
**When** the effective policy for org X is computed
**Then** `min_length = 14` (org override)
**And** all other policies use global defaults

### Scenario: Unset org policy falls back to global
**Given** org X has not configured any password policy
**When** the effective policy for org X is computed
**Then** global defaults are used for all password settings
