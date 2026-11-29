# Scenarios: Passkeys / WebAuthn

## PK-01: Registration

### Scenario: Register a platform authenticator (fingerprint)
**Given** an authenticated user with a password
**When** they initiate passkey registration and authenticate via fingerprint
**Then** the credential is stored in `user_mfa_methods` with `method_type = 'webauthn'`
**And** `metadata` contains `credential_id`, `aaguid`, `sign_count = 0`, `transports = ["internal"]`
**And** an audit event `user.mfa.enabled` is recorded

### Scenario: Register a cross-platform authenticator (security key)
**Given** an authenticated user
**When** they insert a USB security key and complete the registration ceremony
**Then** the credential is stored with `transports = ["usb"]`
**And** the user can assign a device name like "YubiKey 5"

### Scenario: Register multiple passkeys
**Given** a user who already has a passkey for their laptop
**When** they register a second passkey from their phone
**Then** both credentials are stored
**And** the laptop credential ID is excluded from the new registration (prevents re-registration)

---

## PK-02: Authentication

### Scenario: Authenticate with platform authenticator
**Given** a user with a registered passkey
**When** they initiate passkey authentication and verify via fingerprint
**Then** the system validates the assertion signature against the stored public key
**And** `sign_count` is incremented
**And** the user receives an OIDC auth code

### Scenario: Cloned credential detected via sign count
**Given** a passkey with `sign_count = 42`
**When** an authentication attempt arrives with `sign_count = 40`
**Then** the system rejects the authentication
**And** an audit event flags a possible cloned credential

### Scenario: Multiple credentials offered
**Given** a user with 3 registered passkeys (laptop, phone, YubiKey)
**When** the system sends allowed credential IDs
**Then** all 3 credential IDs are included
**And** the browser/authenticator lets the user choose which to use

---

## PK-03: Passkey as MFA

### Scenario: Passkey offered as MFA option after password
**Given** a user with both TOTP and passkey registered
**And** the org enforces MFA
**When** the user enters their correct password
**Then** the MFA page shows both "Enter TOTP code" and "Use your passkey"

### Scenario: User completes MFA with passkey
**Given** a user on the MFA challenge page
**When** they click "Use your passkey" and authenticate via fingerprint
**Then** the system validates the WebAuthn assertion
**And** the user is fully authenticated with an OIDC auth code

---

## PK-04: Passwordless login

### Scenario: User logs in without a password
**Given** a user with a passkey and `password_hash = NULL`
**When** they enter their email and click "Sign in with passkey"
**Then** the system sends a WebAuthn challenge with that user's credential IDs
**And** after biometric verification, the user is authenticated

### Scenario: Passwordless mode disabled for org
**Given** an org with passwordless disabled
**When** a user tries to sign in with only a passkey
**Then** the system requires a password first (passkey is MFA only)

---

## PK-05: Discoverable credentials

### Scenario: Conditional UI suggests passkey on email field focus
**Given** a user with a discoverable credential saved in their browser
**When** they focus the email field on the login page
**Then** the browser shows a passkey suggestion (e.g., "Use passkey for alice@example.com")
**And** selecting it authenticates the user without typing their email

### Scenario: Fallback when conditional UI is not supported
**Given** a browser that does not support `mediation: 'conditional'`
**When** the user visits the login page
**Then** the "Sign in with passkey" button is shown as a fallback
**And** clicking it triggers a standard WebAuthn ceremony after email entry

---

## PK-06: Management

### Scenario: User views their passkeys
**Given** a user with 2 registered passkeys
**When** they open the passkey management page
**Then** they see: device name, type (platform/cross-platform), last used date, created date

### Scenario: User deletes a passkey
**Given** a user with 2 passkeys and a password
**When** they delete one passkey
**Then** the credential is removed from `user_mfa_methods`
**And** an audit event is recorded

### Scenario: Deleting last auth method is blocked
**Given** a user with 1 passkey, no password, and no other MFA
**When** they attempt to delete that passkey
**Then** the system rejects with "Cannot remove your only authentication method"
