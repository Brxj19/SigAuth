# Feature: Social Login

**Status:** Draft
**Priority:** P1 (Tier 1 — market entry)
**Depends on:** Data model rework (`identity_providers`, `user_identities` tables), Hosted pages (HP-01 template engine), OIDC compliance (OIDC-02 consent)

## Overview

Social login lets users authenticate via their existing Google, GitHub, or Microsoft account instead of creating a Vaultic-specific password. This is table-stakes for any modern IdP — 70%+ of developer-focused SaaS apps offer "Sign in with Google/GitHub." For Vaultic, social login is configured per-org: each organization's admin chooses which social providers are enabled and supplies their own OAuth client credentials.

---

## Requirements

### SOC-01: Supported Providers (HIGH)

Launch with three providers. Each is an OIDC/OAuth2 flow:

| Provider | Protocol | Discovery URL |
|---|---|---|
| Google | OIDC | `https://accounts.google.com/.well-known/openid-configuration` |
| GitHub | OAuth2 (non-OIDC) | Manual — no discovery doc |
| Microsoft | OIDC | `https://login.microsoftonline.com/common/v2.0/.well-known/openid-configuration` |

- The system MUST support Google, GitHub, and Microsoft at launch.
- The system SHOULD use a provider-agnostic implementation that makes adding new providers (Apple, GitLab, Bitbucket) a configuration change, not a code change.
- Each provider MUST be implemented as a class with: `authorize_url()`, `exchange_code()`, `fetch_user_profile()` methods.
- GitHub does NOT support OIDC — it uses OAuth2 with a separate `/user` API call. The implementation MUST handle this.

### SOC-02: Per-Org Configuration (HIGH)

- Org admins MUST be able to enable/disable each social provider for their organization.
- Org admins MUST supply their own OAuth client_id and client_secret for each provider (Vaultic does NOT use a shared app).
- Configuration is stored in the `identity_providers` table (defined in data model spec).
- The admin console MUST provide a UI for configuring social providers.
- The system MUST validate the client_id/client_secret by making a test request at configuration time.

### SOC-03: Login Flow (HIGH)

```
User clicks "Sign in with Google"
  → Vaultic redirects to Google's authorize endpoint
  → User authenticates at Google
  → Google redirects back to Vaultic callback
  → Vaultic exchanges the code for tokens
  → Vaultic fetches user profile from Google
  → Vaultic looks up or creates user_identity record
  → Vaultic issues its own auth code and redirects to the client app
```

- The callback URL MUST be `{ISSUER_URL}/api/v1/auth/social/{provider}/callback`.
- The system MUST validate the `state` parameter to prevent CSRF (generate server-side, verify on callback).
- The system MUST request minimum scopes: `openid email profile` (Google/Microsoft) or `user:email` (GitHub).

### SOC-04: Account Linking (HIGH)

When a social login callback arrives, the system MUST:

1. Look up `user_identities` by (provider_id, external_id).
2. If found → log in that user.
3. If NOT found → look up `users` by email (from the social profile).
4. If email matches an existing user → create a `user_identity` link and log in. This is "auto-linking by email" and is safe because the social provider has verified the email.
5. If NO email match → create a new user + user_identity record. The user MUST be placed in the org that owns the identity_provider configuration.
6. If the social provider does not return a verified email → the system MUST NOT auto-link. The user must verify their email separately.

- The system MUST store the external user ID, email, and profile data in `user_identities`.
- The system MUST update `last_login_at` and `profile_data` on each social login.

### SOC-05: Hosted Page Integration (HIGH)

- The hosted login page MUST display social login buttons below the email/password form.
- Buttons MUST only appear for providers that the org has enabled.
- Each button MUST show the provider's official icon and name ("Sign in with Google").
- The layout MUST be: email/password form → divider ("or") → social login buttons.
- If the org has NO social providers enabled, the social login section MUST NOT render.

### SOC-06: MFA After Social Login (MEDIUM)

- If the org enforces MFA (`org_security_policies.enforce_mfa = true`), users who log in via social providers MUST still complete MFA.
- The flow is: social callback → Vaultic verifies identity → MFA challenge → auth code issued.
- If the user has no MFA method set up, they MUST be prompted to set up TOTP before proceeding.

### SOC-07: Token Claims (MEDIUM)

- Tokens issued after social login MUST include the same claims as password-based login (roles, permissions, groups, org_id).
- The ID token SHOULD include an `amr` (Authentication Methods References) claim indicating social login: `["social:{provider}"]`.
- The `user_identities.provider_id` MUST NOT appear in tokens (internal implementation detail).

### SOC-08: Unlinking (LOW)

- Users MUST be able to unlink a social provider from their account (via admin console or `/me` endpoint).
- Unlinking MUST be blocked if the user has no password set and no other social provider linked (they'd be locked out).
- Unlinking MUST create an audit log entry.

---

## API

### POST /api/v1/auth/social/{provider}/authorize
Initiates the social login flow. Returns a redirect URL to the provider.

### GET /api/v1/auth/social/{provider}/callback
OAuth callback. Exchanges code, fetches profile, links/creates user, issues Vaultic auth code.

### Admin API
- `POST /api/v1/organizations/{org_id}/identity-providers` — create provider config
- `GET /api/v1/organizations/{org_id}/identity-providers` — list provider configs
- `PATCH /api/v1/organizations/{org_id}/identity-providers/{id}` — update config
- `DELETE /api/v1/organizations/{org_id}/identity-providers/{id}` — remove provider

---

## Out of Scope

- Apple Sign In — requires special entitlements, deferred
- SAML-based social login — covered in SAML spec
- Social login for the admin console itself (admin console uses password + MFA)
- Custom OAuth2 providers per org — Tier 2 (use `identity_providers.type = "oidc"` with custom config)

---

## Decisions (resolved)

- [x] **Auto-linking by email:** Configurable per org, default `false`. Require verified email + explicit confirmation. Auto-link only when the provider guarantees `email_verified: true` (Google, Microsoft — never blindly trust unverified GitHub emails). Prevents pre-account takeover attacks.
- [x] **Default group for social-created users:** Yes, optional `default_group_id` on the org (or per identity provider), defaulting to the org's `members` group if configured.
- [x] **Rate limit on social callback:** Yes — strict IP-based rate limit (30 req/min/IP) plus mandatory single-use signed/Redis-backed `state` + PKCE validation to reject forged or replayed callbacks.
