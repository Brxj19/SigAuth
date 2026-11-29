# Scenarios: SMS OTP / SMS MFA

## SMS-02: OTP Generation and Verification

### Scenario: OTP generated and sent via SMS
**Given** user Alice has phone number `+15551234567` registered
**When** she selects "Send SMS code" on the MFA page
**Then** a 6-digit OTP is generated and hashed
**And** the hash is stored in Redis with TTL = 5 minutes
**And** the plaintext OTP is sent to `+15551234567` via the SMS provider

### Scenario: Valid OTP is accepted
**Given** Alice received OTP `482913`
**When** she enters `482913` within 5 minutes
**Then** the OTP is verified (timing-safe HMAC comparison)
**And** the Redis key is deleted (single-use)
**And** authentication succeeds

### Scenario: Wrong OTP increments attempt counter
**Given** Alice received an OTP
**When** she enters a wrong code
**Then** the attempt counter increments (1 of 3)
**And** she is told "Incorrect code. 2 attempts remaining."

### Scenario: 3 wrong attempts invalidate the OTP
**Given** Alice has entered 2 wrong codes
**When** she enters a third wrong code
**Then** the OTP is invalidated (Redis key deleted)
**And** she must request a new OTP

---

## SMS-03: SMS as MFA

### Scenario: Phone number verification on registration
**Given** Alice adds phone number `+15551234567` as an MFA method
**When** the system sends a verification OTP
**And** Alice enters the correct code
**Then** the phone number is confirmed and stored
**And** SMS MFA is enabled for Alice

### Scenario: MFA options include SMS alongside TOTP and passkey
**Given** Alice has TOTP, passkey, and SMS MFA configured
**When** she reaches the MFA challenge page after password entry
**Then** she sees three options: "Authenticator app", "Passkey", "SMS to +1•••••4567"

---

## SMS-05: Phone Number Management

### Scenario: Changing phone number requires re-verification
**Given** Alice's phone number is `+15551234567`
**When** she changes it to `+15559876543`
**Then** an OTP is sent to the NEW number `+15559876543`
**And** the change is not saved until the OTP is verified

### Scenario: Cannot remove last MFA method
**Given** Alice has only SMS MFA and the org requires MFA
**When** she tries to remove her phone number
**Then** the system rejects with "Cannot remove your only MFA method. Set up an alternative first."

---

## SMS-06: Rate Limiting

### Scenario: Fourth SMS in 10 minutes is blocked
**Given** Alice has received 3 OTPs in the last 10 minutes
**When** she requests a fourth
**Then** the system returns "Too many attempts. Try again in X minutes."
**And** no SMS is sent

### Scenario: Org-wide rate limit
**Given** org X has sent 50 OTPs this hour
**When** any user in org X requests another
**Then** the system blocks the request until the hourly window resets

---

## SMS-07: Security

### Scenario: Admin sees security warning
**Given** an org admin enables SMS MFA in org policies
**When** the settings page loads
**Then** a warning is displayed: "SMS is vulnerable to SIM swapping attacks. Consider recommending stronger alternatives."
