# Scenarios: Email Templates

## EMAIL-01: Template Engine

### Scenario: Password reset email renders from Jinja2 template
**Given** a user requests a password reset
**When** the system sends the email
**Then** the email body is rendered from `templates/emails/password_reset.html`
**And** the template receives context variables: `user_name`, `reset_link`, `branding`, `locale`
**And** no string concatenation is used

### Scenario: Both HTML and plain-text versions are sent
**Given** a password reset email is sent
**When** the recipient's email client receives it
**Then** the message has `Content-Type: multipart/alternative`
**And** includes both `text/html` and `text/plain` parts

---

## EMAIL-02: Base Layout

### Scenario: Email renders correctly in Gmail
**Given** a welcome email sent to a Gmail user
**When** the user opens it in Gmail web
**Then** the layout is 600px centered
**And** the logo displays in the header
**And** the CTA button is styled with inline CSS (not stripped)

### Scenario: Email renders with org branding
**Given** Acme Corp has branding configured
**When** a welcome email is sent to a user in Acme's org
**Then** Acme's logo is in the header
**And** the CTA button uses Acme's primary color
**And** the footer shows "Acme Corp" and their support link

---

## EMAIL-03: Email Types

### Scenario: Welcome email sent on user creation
**Given** a new user is created via the signup flow (not SSO)
**When** the user is created
**Then** a welcome email is sent with a verification link
**And** the link contains an HMAC-signed token
**And** the link expires in 24 hours

### Scenario: Account lockout notification sent
**Given** a user has failed 5 login attempts
**When** the account is locked
**Then** a lockout email is sent with the lockout duration
**And** the email includes "If this wasn't you, contact support"

### Scenario: New device login notification
**Given** a user logs in from an IP/device not seen before
**When** the login succeeds
**Then** a "login from new device" email is sent
**And** it includes the device info, IP, and approximate location
**And** a "Not you? Secure your account" link

---

## EMAIL-05: Delivery

### Scenario: Email sent via SMTP
**Given** SMTP is configured with SendGrid credentials
**When** a password reset email is triggered
**Then** the email is sent asynchronously via SMTP
**And** the HTTP response to the user returns before the email is sent

### Scenario: Failed delivery is logged
**Given** SMTP credentials are wrong
**When** the system attempts to send an email
**Then** the error is logged with structured fields (recipient redacted, error message)
**And** the email content (which may contain tokens) is NOT logged

---

## EMAIL-06: Rate Limiting

### Scenario: Fourth password reset in one hour is silently dropped
**Given** `user@example.com` has received 3 password reset emails in the last hour
**When** a fourth reset is requested
**Then** the API returns 200 (same as success — no enumeration)
**And** no email is sent
**And** a log entry records the rate limit hit

### Scenario: Different email types have separate limits
**Given** `user@example.com` has received 3 password reset emails this hour
**When** a welcome email is triggered for the same address
**Then** the welcome email is sent (separate counter, under the 20/hour total limit)

---

## EMAIL-08: Testing

### Scenario: Admin sends a test email
**Given** an org admin on the email settings page
**When** they click "Send test email" for the password reset template
**Then** an email is sent to the admin's own email address
**And** the subject is prefixed with `[TEST]`
**And** the email renders with the org's current branding
