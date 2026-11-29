# Scenarios: Custom Domains

## CD-01: Domain Registration

### Scenario: Register and verify a custom domain
**Given** an org admin for Acme Corp
**When** they register `auth.acme.com` and create the CNAME record pointing to `proxy.vaultic.dev`
**Then** the system verifies DNS resolution
**And** the domain status moves from `pending_verification` to `verified`
**And** TLS certificate provisioning begins

### Scenario: DNS verification fails
**Given** an org admin registers `auth.acme.com` but no CNAME record exists
**When** the system checks DNS
**Then** the domain stays in `pending_verification`
**And** the admin sees "DNS record not found — add a CNAME for auth.acme.com pointing to proxy.vaultic.dev"

---

## CD-02: TLS Certificate

### Scenario: Certificate auto-provisioned via Let's Encrypt
**Given** domain `auth.acme.com` is DNS-verified
**When** the system requests a certificate from Let's Encrypt
**Then** a valid TLS certificate is provisioned and installed
**And** `https://auth.acme.com` serves with the valid cert
**And** domain status moves to `active`

### Scenario: Certificate auto-renewed before expiry
**Given** the certificate for `auth.acme.com` expires in 25 days
**When** the renewal job runs
**Then** a new certificate is provisioned and swapped in with zero downtime

---

## CD-04: OIDC Issuer

### Scenario: Discovery document uses custom domain
**Given** Acme's custom domain `auth.acme.com` is active
**When** `GET https://auth.acme.com/.well-known/openid-configuration` is called
**Then** `issuer` is `https://auth.acme.com`
**And** `authorization_endpoint` is `https://auth.acme.com/api/v1/auth/authorize`
**And** `jwks_uri` is `https://auth.acme.com/.well-known/jwks.json`

### Scenario: Tokens issued with custom issuer
**Given** a user authenticates via `auth.acme.com`
**When** tokens are issued
**Then** the access token has `iss = "https://auth.acme.com"`
**And** the token is verifiable via the JWKS at `auth.acme.com`

---

## CD-05: Cookie Domain

### Scenario: SSO cookie scoped to custom domain
**Given** Acme's custom domain is active
**When** a user logs in at `auth.acme.com`
**Then** the SSO cookie is set for domain `auth.acme.com`
**And** the cookie is not visible to `auth.vaultic.dev`

---

## CD-07: Email Links

### Scenario: Password reset uses custom domain
**Given** Acme has `auth.acme.com` active
**When** a user in Acme's org requests a password reset
**Then** the email contains a link to `https://auth.acme.com/reset-password?token=...`
**And** NOT a link to `auth.vaultic.dev`

---

## CD-08: Domain Removal

### Scenario: Removing custom domain reverts to default
**Given** Acme has `auth.acme.com` active with 50 users
**When** the admin removes the custom domain
**Then** all endpoints revert to `auth.vaultic.dev`
**And** existing SSO sessions are invalidated (cookie domain changed)
**And** the admin is warned about SAML reconfiguration
**And** the TLS certificate is cleaned up
