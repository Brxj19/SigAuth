# Scenarios: JavaScript SDK

## SDK-JS-01: OIDC Authorization Code + PKCE

### Scenario: Login redirects with PKCE parameters
**Given** a VaulticClient configured with `domain`, `clientId`, and `redirectUri`
**When** `client.login()` is called
**Then** the browser is redirected to `{domain}/api/v1/auth/authorize`
**And** the URL includes `response_type=code`, `client_id`, `redirect_uri`, `code_challenge`, `code_challenge_method=S256`, `state`, and `scope=openid profile email`
**And** `code_verifier` is stored in `sessionStorage`

### Scenario: Callback exchanges code for tokens
**Given** the user was redirected back with `?code=abc123&state=xyz`
**When** `client.handleCallback()` is called
**Then** the SDK sends `POST /api/v1/auth/token` with `grant_type=authorization_code`, the code, and the `code_verifier` from `sessionStorage`
**And** tokens are stored in memory
**And** `code_verifier` is removed from `sessionStorage`

### Scenario: State mismatch is rejected
**Given** the callback URL has `state=wrong`
**When** `client.handleCallback()` is called
**Then** a `VaulticAuthError` is thrown with code `'state_mismatch'`

---

## SDK-JS-02: Token Management

### Scenario: Tokens are stored in memory only
**Given** a successful token exchange
**When** the page is refreshed
**Then** `client.isAuthenticated()` returns `false`
**And** no tokens exist in `localStorage` or `sessionStorage`

### Scenario: User claims are decoded from id_token
**Given** a valid id_token is in memory
**When** `client.getUser()` is called
**Then** it returns `{ sub, email, name, org_id, roles, groups }` from the JWT payload
**And** no network call is made

---

## SDK-JS-03: Silent Token Refresh

### Scenario: Access token is refreshed before expiry
**Given** an access token that expires in 300 seconds
**When** 240 seconds pass (300 - 60 buffer)
**Then** the SDK automatically calls `POST /api/v1/auth/token` with `grant_type=refresh_token`
**And** the new access token replaces the old one in memory

### Scenario: Concurrent refresh requests are deduplicated
**Given** the access token just expired
**When** two components call `client.getAccessToken()` simultaneously
**Then** only one refresh request is sent to the server
**And** both callers receive the same new access token

### Scenario: Failed refresh emits session_expired
**Given** the refresh token is invalid or expired
**When** the SDK attempts a refresh and receives 401
**Then** a `session_expired` event is emitted
**And** `client.isAuthenticated()` returns `false`

---

## SDK-JS-04: Login / Logout

### Scenario: Logout clears state and redirects
**Given** an authenticated user
**When** `client.logout()` is called
**Then** in-memory tokens are cleared
**And** the browser is redirected to `{domain}/api/v1/auth/logout?post_logout_redirect_uri={redirectUri}`

### Scenario: Force re-authentication
**Given** an authenticated user with an active SSO session
**When** `client.login({ prompt: 'login' })` is called
**Then** the authorize URL includes `prompt=login`
**And** the user is forced to enter credentials again

---

## SDK-JS-06: React Integration

### Scenario: VaulticProvider initializes the SDK
**Given** a React app wrapped in `<VaulticProvider domain="..." clientId="...">`
**When** the app renders
**Then** the SDK client is initialized and available via `useVaultic()`

### Scenario: ProtectedRoute redirects unauthenticated users
**Given** a route wrapped in `<ProtectedRoute>`
**When** an unauthenticated user navigates to it
**Then** they are redirected to the Vaultic login page
**And** after login, they return to the original route
