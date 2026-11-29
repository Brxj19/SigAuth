# Feature: SAML 2.0

**Status:** Draft
**Priority:** P1 (Tier 1 — market entry, primary revenue feature)
**Depends on:** Data model rework (`identity_providers` table), Hosted pages (HP-01)

## Overview

SAML 2.0 is the enterprise SSO protocol. Every large company (1000+ employees) uses SAML to let their employees sign in to SaaS tools via their corporate identity provider (Okta, Azure AD, Google Workspace). For Vaultic's customers — B2B SaaS builders — the question from THEIR enterprise customers is always "do you support SAML SSO?" SAML support is Vaultic's primary revenue feature at $50-100 per connection per month.

Vaultic needs SAML in two roles:
1. **As Service Provider (SP)** — accept inbound SAML assertions from enterprise IdPs (Okta, Azure AD). This is the revenue feature.
2. **As Identity Provider (IdP)** — issue SAML assertions to service providers. This lets Vaultic act as the enterprise's centralized IdP.

Tier 1 focuses on role 1 (SP). Role 2 (IdP) is Tier 2.

---

## Requirements

### SAML-01: Inbound SAML (SP-Initiated SSO) (HIGH)

The primary flow — Vaultic's customer's enterprise user logs in:

```
Enterprise User visits SaaS App
  → SaaS App redirects to Vaultic /authorize
  → Vaultic detects org has SAML configured
  → Vaultic redirects to enterprise IdP (Okta/Azure AD)
  → User authenticates at enterprise IdP
  → Enterprise IdP POSTs SAML Response to Vaultic ACS endpoint
  → Vaultic validates assertion, creates/links user
  → Vaultic issues OIDC auth code to SaaS App
```

- The system MUST implement the SAML 2.0 Web Browser SSO Profile (SP-initiated).
- The system MUST support HTTP-POST binding for the Assertion Consumer Service (ACS).
- The system MUST support HTTP-Redirect binding for the AuthnRequest.
- The ACS endpoint MUST be `{ISSUER_URL}/api/v1/auth/saml/{connection_id}/acs`.
- The SP metadata endpoint MUST be `{ISSUER_URL}/api/v1/auth/saml/{connection_id}/metadata`.

### SAML-02: Assertion Validation (CRITICAL)

- The system MUST validate the SAML Response signature using the IdP's X.509 certificate.
- The system MUST validate the assertion's `Audience` matches Vaultic's SP Entity ID.
- The system MUST validate the `NotBefore` and `NotOnOrAfter` conditions (with clock skew tolerance of 60 seconds).
- The system MUST validate the `InResponseTo` matches the original AuthnRequest ID.
- The system MUST reject assertions with no signature or invalid signature.
- The system MUST reject replayed assertions (track assertion IDs in Redis with TTL = NotOnOrAfter + 60s).
- The system SHOULD validate the `Destination` attribute matches the ACS URL.
- The system MUST use a battle-tested SAML library (`python3-saml` or `pysaml2`), NOT a hand-rolled implementation.

### SAML-03: Connection Configuration (HIGH)

Each SAML connection is per-org and stored in the `identity_providers` table with `type = 'saml'`.

- Org admins MUST be able to configure a SAML connection with:
  - IdP Entity ID
  - IdP SSO URL (redirect binding)
  - IdP X.509 certificate (PEM format, pasted or uploaded)
  - OR: IdP Metadata URL (the system fetches and parses the metadata XML)
- The system MUST auto-populate fields when a metadata URL is provided.
- The admin console MUST display the SP metadata (Entity ID, ACS URL, certificate) so the admin can configure the enterprise IdP.
- The system MUST support multiple SAML connections per org (an org might have employees from different companies).

### SAML-04: Attribute Mapping (HIGH)

Enterprise IdPs send user attributes in the SAML assertion. Names vary by IdP.

- The system MUST support configurable attribute mapping:
  - `email` ← maps from assertion attribute (default: `http://schemas.xmlsoap.org/ws/2005/05/identity/claims/emailaddress` or `email` or `Email`)
  - `first_name` ← (default: `givenName` or `firstName` or `http://schemas.xmlsoap.org/ws/2005/05/identity/claims/givenname`)
  - `last_name` ← (default: `surname` or `lastName` or `http://schemas.xmlsoap.org/ws/2005/05/identity/claims/surname`)
  - `external_id` ← (default: `NameID`)
- The system MUST try common attribute names automatically (convention-over-configuration).
- The admin SHOULD be able to override mappings for non-standard IdPs.

### SAML-05: User Provisioning (HIGH)

When a SAML assertion is received for a user:

1. Look up `user_identities` by (provider_id, external_id from NameID).
2. If found → log in that user, update profile from assertion attributes.
3. If NOT found → look up `users` by email.
4. If email match → link and log in (auto-link, same as social login).
5. If NO match → **Just-In-Time (JIT) provisioning**: create user in the org with attributes from the assertion.

- JIT provisioning MUST be configurable per connection (enable/disable).
- If JIT is disabled and the user doesn't exist, the system MUST return an error.
- JIT-provisioned users MUST have `password_hash = NULL` (they authenticate via SAML only).
- JIT-provisioned users SHOULD be added to a configurable default group.

### SAML-06: SP Metadata (MEDIUM)

- The system MUST expose SP metadata XML at the metadata endpoint.
- The metadata MUST include:
  - SP Entity ID (`{ISSUER_URL}`)
  - ACS URL with POST binding
  - NameID format: `urn:oasis:names:tc:SAML:1.1:nameid-format:emailAddress`
  - SP signing certificate (optional, for signed AuthnRequests)

### SAML-07: IdP-Initiated SSO (MEDIUM)

- The system SHOULD support IdP-initiated SSO (the user starts at the enterprise IdP, not at the SaaS app).
- This is a SAML Response arriving at the ACS without a prior AuthnRequest.
- The system MUST validate the assertion normally (signature, audience, conditions).
- The system MUST require the connection to be explicitly configured to allow IdP-initiated SSO (it's a less secure flow — no `InResponseTo` to validate).

### SAML-08: Single Logout (LOW)

- The system MAY support SAML Single Logout (SLO) in Tier 1.
- If not implemented, the system MUST gracefully ignore SLO requests (don't error).
- Full SLO support is Tier 2.

---

## Out of Scope (Tier 1)

- Vaultic as SAML IdP (issuing assertions) — Tier 2
- SAML artifact binding — not needed, POST binding is sufficient
- Encrypted assertions — Tier 2 (most IdPs don't require it)
- SP-initiated SLO — Tier 2
- SCIM provisioning alongside SAML — separate spec (`features/scim/`)

---

## Decisions (resolved)

- [x] **SAML library:** Use `pysaml2`. Vaultic needs both SP and IdP roles; `pysaml2` supports both natively and receives active security maintenance. Strictly enforce `defusedxml` / hardened XML parsing.
- [x] **Billing model:** Per SAML connection ($50–75/connection/month), matching WorkOS's proven model while undercutting their $125 price point.
- [x] **SP signing key:** Dedicated SAML signing/encryption key pair (per org or separate key purpose). Never reuse OIDC JWT signing keys — separates rotation schedules, certificate formats (X.509), and blast radius.
