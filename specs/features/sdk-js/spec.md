# Feature: JavaScript SDK

**Status:** Draft
**Priority:** P1 (Tier 1 — market entry)
**Depends on:** OIDC compliance (OIDC-01 through OIDC-08), Token revocation endpoint

## Overview

A first-party JavaScript/TypeScript SDK for integrating Vaultic into web applications. This is the most critical SDK — every B2B SaaS customer who uses Vaultic will need a frontend SDK. The SDK wraps OIDC flows so developers don't need to understand PKCE, token storage, or silent refresh.

Competing SDKs (Auth0.js, Firebase Auth, Clerk.js) are the bar. Vaultic's SDK must be at least as simple for the happy path while being transparent (no magic, no hidden iframes, no lock-in).

**Package:** `@vaultic/sdk` (npm)

---

## Requirements

### SDK-JS-01: OIDC Authorization Code + PKCE (HIGH)

- The SDK MUST implement the Authorization Code flow with PKCE for SPAs.
- The SDK MUST handle:
  - Generating `code_verifier` and `code_challenge` (S256)
  - Building the `/authorize` URL with correct parameters
  - Handling the callback redirect (extract `code` from URL, exchange for tokens)
  - Storing `code_verifier` in `sessionStorage` (not `localStorage`, not cookies)
- The SDK MUST support `response_type=code` only. Implicit flow MUST NOT be supported.

### SDK-JS-02: Token Management (HIGH)

- The SDK MUST store tokens securely:
  - `access_token` — in-memory only (JavaScript variable). Never persisted to storage.
  - `refresh_token` — in `httpOnly` cookie set by the server (the SDK itself never sees it), OR in-memory if the server doesn't set cookies.
  - `id_token` — in-memory, used for user profile display.
- The SDK MUST decode the `id_token` (JWT) to extract user claims without a network call.
- The SDK MUST NOT store tokens in `localStorage` (XSS-accessible).

### SDK-JS-03: Silent Token Refresh (HIGH)

- The SDK MUST automatically refresh the access token before it expires.
- Refresh strategy:
  1. If the server sets an `httpOnly` refresh cookie → the SDK calls `POST /api/v1/auth/token` with `grant_type=refresh_token` and the cookie is sent automatically.
  2. If in-memory refresh token → the SDK includes it in the request body.
- The SDK MUST schedule a refresh at `(expires_in - buffer)` seconds (buffer = 60 seconds).
- If refresh fails (401), the SDK MUST emit a `session_expired` event and clear local state.
- The SDK MUST handle concurrent refresh requests (only one refresh in-flight, others wait for it).

### SDK-JS-04: Login / Logout (HIGH)

- `client.login()` — redirects to Vaultic's `/authorize` endpoint with PKCE params.
- `client.handleCallback()` — called on the redirect URI page, exchanges the code for tokens.
- `client.logout()` — clears local state and redirects to Vaultic's `/api/v1/auth/logout` endpoint (which also clears the browser SSO session).
- `client.login({ prompt: 'login' })` — forces re-authentication.
- `client.login({ prompt: 'none' })` — silent check if the user has an active SSO session.

### SDK-JS-05: User Info (MEDIUM)

- `client.getUser()` — returns the decoded `id_token` claims (sub, email, name, org_id, roles, groups).
- `client.isAuthenticated()` — returns `true` if a valid (non-expired) access token exists in memory.
- `client.getAccessToken()` — returns the current access token (refreshing first if expired).
- The SDK MUST expose an `onAuthStateChange(callback)` method for reactive frameworks.

### SDK-JS-06: Framework Integrations (MEDIUM)

- The SDK MUST provide a React hook package `@vaultic/react`:
  - `<VaulticProvider>` — wraps the app, initializes the SDK client.
  - `useVaultic()` — returns `{ user, isAuthenticated, isLoading, login, logout, getAccessToken }`.
  - `<ProtectedRoute>` — redirects to login if not authenticated.
- Framework packages depend on the core `@vaultic/sdk`.
- Vue and Angular packages are Tier 2.

### SDK-JS-07: Configuration (LOW)

```typescript
const client = new VaulticClient({
  domain: 'auth.example.com',       // Vaultic instance URL
  clientId: 'app_xxxxxxxxxxxx',     // Application client_id
  redirectUri: 'http://localhost:3000/callback',
  scopes: ['openid', 'profile', 'email'],  // defaults
  audience: 'https://api.example.com',      // optional, for API authorization
});
```

- Configuration MUST require only `domain`, `clientId`, and `redirectUri`.
- All other options MUST have sensible defaults.

### SDK-JS-08: Error Handling (LOW)

- The SDK MUST throw typed errors:
  - `VaulticAuthError` — authentication failures (invalid code, expired token)
  - `VaulticNetworkError` — network failures (server unreachable)
  - `VaulticConfigError` — misconfiguration (missing required params)
- Errors MUST include a `code` field (e.g., `'invalid_grant'`, `'session_expired'`) for programmatic handling.

---

## Package Structure

```
@vaultic/sdk/
  src/
    client.ts          — VaulticClient class
    pkce.ts            — PKCE helper (code_verifier, code_challenge)
    token.ts           — Token storage, decode, refresh scheduling
    errors.ts          — Error types
    types.ts           — TypeScript interfaces
    index.ts           — Public API exports
  
@vaultic/react/
  src/
    provider.tsx       — VaulticProvider context
    hooks.ts           — useVaultic, useAuth
    components.tsx     — ProtectedRoute
    index.ts           — Public exports
```

---

## Out of Scope

- Server-side token validation (that's `@vaultic/node` — Tier 2)
- Admin API SDK (managing users/orgs/apps programmatically) — Tier 2
- Vue / Angular / Svelte integrations — Tier 2
- Offline support / service worker token refresh — not planned
- WebAuthn/passkey from the SDK (the hosted page handles it) — Tier 2

---

## Decisions (resolved)

- [x] **Redirect vs popup:** Redirect-first in v1; add popup as optional helper only if requested. Redirect + PKCE works everywhere (mobile webviews, Safari ITP); popups suffer COOP/COEP and mobile-browser breakage.
- [x] **`@vaultic/react` packaging:** Separate package (`@vaultic/react`) depending on `@vaultic/sdk`. Keeps the core SDK zero-React-dep for Node, Vue, Svelte, SolidJS, and vanilla JS.
- [x] **ESM vs CJS:** Ship dual ESM + CJS (trivial with `tsup` / `unbuild`) to avoid breaking older Node/Jest/CJS projects.
