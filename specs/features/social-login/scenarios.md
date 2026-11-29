# Scenarios: Social Login

## SOC-03: Login flow

### Scenario: First-time Google login creates account
**Given** org X has Google social login enabled
**And** no user with email `alice@gmail.com` exists in org X
**When** Alice clicks "Sign in with Google" and authenticates at Google
**Then** Vaultic creates a new user record with `alice@gmail.com` in org X
**And** a `user_identity` linking Alice to her Google account is created
**And** Vaultic issues an authorization code and redirects to the client app

### Scenario: Returning social login skips password
**Given** Alice has previously linked her Google account
**When** Alice clicks "Sign in with Google" and authenticates at Google
**Then** Vaultic logs Alice in without asking for a Vaultic password
**And** `user_identities.last_login_at` is updated

### Scenario: Social login with invalid state
**Given** Alice initiates a Google login
**When** the callback arrives with a `state` that doesn't match any pending flow
**Then** the system rejects the callback with an error
**And** no user is logged in

---

## SOC-04: Account linking

### Scenario: Auto-link by verified email
**Given** a user `bob@company.com` already exists in org X (created via password)
**And** org X has GitHub social login enabled
**When** Bob clicks "Sign in with GitHub" and his GitHub email is `bob@company.com` (verified)
**Then** a `user_identity` linking Bob's existing account to GitHub is created
**And** Bob is logged in as his existing account (not a new account)

### Scenario: No auto-link for unverified email
**Given** a user `carol@company.com` exists in org X
**When** Carol logs in via a social provider that returns her email as unverified
**Then** the system does NOT auto-link to the existing account
**And** Carol sees an error asking her to verify her email or use password login

---

## SOC-05: Hosted page

### Scenario: Social buttons shown when providers configured
**Given** org X has Google and GitHub enabled
**When** the hosted login page renders for org X's app
**Then** "Sign in with Google" and "Sign in with GitHub" buttons appear
**And** "Sign in with Microsoft" does NOT appear

### Scenario: No social section when no providers configured
**Given** org Y has no social providers enabled
**When** the hosted login page renders for org Y's app
**Then** no social login buttons or divider appear

---

## SOC-06: MFA after social login

### Scenario: MFA enforced after social login
**Given** org X enforces MFA and Alice logs in via Google
**And** Alice has TOTP set up
**When** the Google callback completes
**Then** Alice is shown the MFA verification page before the auth code is issued

---

## SOC-08: Unlinking

### Scenario: Unlink blocked when no other auth method
**Given** Alice has only Google linked and no password set
**When** Alice tries to unlink Google
**Then** the system rejects with "You must set a password or link another provider before unlinking"

### Scenario: Successful unlink
**Given** Alice has a password AND Google linked
**When** Alice unlinks Google
**Then** the `user_identity` record is removed
**And** an audit log entry is created
**And** Alice can still log in with her password
