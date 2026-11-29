# Scenarios: OIDC Compliance Fixes

## OIDC-01: prompt parameter

### Scenario: prompt=login forces re-authentication
**Given** a user has an active browser session
**When** `/authorize?...&prompt=login` is called
**Then** the user is shown the login form
**And** the browser SSO session is NOT used to auto-complete the flow

### Scenario: prompt=none with active session
**Given** a user has an active browser session and has previously consented to the app's scopes
**When** `/authorize?...&prompt=none` is called
**Then** the server redirects to `redirect_uri` with an authorization code and the original state
**And** no UI is shown

### Scenario: prompt=none without session
**Given** no browser session exists
**When** `/authorize?...&prompt=none` is called
**Then** the server redirects to `redirect_uri` with `error=login_required` and the original state
**And** no UI is shown

### Scenario: prompt=none without consent
**Given** a user has an active session but has NOT consented to the app's scopes
**When** `/authorize?...&prompt=none` is called
**Then** the server redirects to `redirect_uri` with `error=consent_required` and the original state

### Scenario: prompt=consent forces consent screen
**Given** a user has an active session and has previously consented
**When** `/authorize?...&prompt=consent` is called
**Then** the consent screen is shown even though consent was previously given

---

## OIDC-02: Consent screen

### Scenario: First-time consent required
**Given** a user logs in to an application for the first time
**When** authentication succeeds
**Then** a consent screen is shown with the app name, logo, and requested scopes
**And** the user must click "Allow" before an auth code is issued

### Scenario: Consent denied
**Given** a user is on the consent screen
**When** the user clicks "Deny"
**Then** the server redirects to `redirect_uri` with `error=access_denied` and the original state
**And** no authorization code is issued

### Scenario: Repeat login with existing consent
**Given** a user has previously consented to `openid profile email` for app X
**When** the user authenticates to app X requesting the same scopes
**Then** consent is skipped and an auth code is issued directly

### Scenario: Scope upgrade requires new consent
**Given** a user previously consented to `openid` for app X
**When** the user authenticates to app X requesting `openid profile email`
**Then** the consent screen is shown for the additional scopes

---

## OIDC-03: Token revocation

### Scenario: Revoke a valid refresh token
**Given** a client has a valid refresh token
**When** `POST /revoke` is called with the token and client credentials
**Then** the server responds with HTTP 200
**And** the refresh token and all tokens in its family are revoked

### Scenario: Revoke an already-revoked token
**Given** a client has a previously-revoked token
**When** `POST /revoke` is called with the token
**Then** the server responds with HTTP 200 (success, per RFC 7009)

### Scenario: Revoke without client authentication
**Given** a request to `POST /revoke` without Basic auth or client_id/client_secret
**When** the request is made
**Then** the server responds with HTTP 401

---

## OIDC-04: Discovery document

### Scenario: Discovery doc includes all required fields
**Given** the server is running
**When** `GET /.well-known/openid-configuration` is called
**Then** the response includes `introspection_endpoint`
**And** the response includes `token_endpoint_auth_methods_supported`
**And** the response includes `claims_supported`
**And** the response includes `revocation_endpoint` (after OIDC-03)

---

## OIDC-05: Auth code lifetime

### Scenario: Auth code expires after 5 minutes
**Given** an authorization code was issued
**When** the client tries to exchange it after 5 minutes and 1 second
**Then** the token endpoint responds with `error=invalid_grant`

### Scenario: Auth code reuse triggers token revocation
**Given** an authorization code has been successfully exchanged once
**When** the same code is presented again
**Then** the token endpoint responds with `error=invalid_grant`
**And** all tokens that were issued from the first exchange are revoked
