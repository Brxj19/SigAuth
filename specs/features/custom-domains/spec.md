# Feature: Custom Domains

**Status:** Draft
**Priority:** P2 (Tier 2 — enterprise ready)
**Depends on:** Org branding (Tier 1), SAML 2.0 (Tier 1), TLS infrastructure

## Overview

Custom domains let each Vaultic customer use their own domain for auth pages instead of Vaultic's default domain. Instead of `auth.vaultic.dev/org/acme/login`, users see `login.acme.com`. This is a premium feature — it's the difference between "using a third-party auth tool" and "having your own auth infrastructure."

Custom domains affect every URL in the auth flow: the OIDC issuer, redirect URIs, SAML ACS endpoints, cookie domains, JWKS endpoints, and email links. Getting this wrong breaks authentication.

---

## Requirements

### CD-01: Domain Registration (HIGH)

- Org admins MUST be able to register a custom domain via the admin console or API.
- Registration requires:
  - The desired domain (e.g., `auth.acme.com`)
  - DNS verification via CNAME record: `auth.acme.com CNAME proxy.vaultic.dev`
  - OR DNS verification via TXT record: `_vaultic-verify.acme.com TXT "vaultic-verify=abc123"`
- The system MUST verify domain ownership before activation.
- Each org MAY have one custom domain (multiple custom domains per org is Tier 3).

### CD-02: TLS Certificate Provisioning (HIGH)

- The system MUST automatically provision a TLS certificate for the custom domain.
- Certificate provisioning MUST use Let's Encrypt (ACME protocol) with HTTP-01 or DNS-01 challenge.
- Certificates MUST be auto-renewed before expiry (at 30 days before expiry).
- The system MUST serve HTTPS on the custom domain with a valid certificate.
- Certificate state (issued, pending, failed) MUST be visible in the admin console.

### CD-03: Request Routing (HIGH)

- Incoming requests on a custom domain MUST be routed to the correct org.
- Routing strategy: reverse proxy (Caddy, Nginx, or Traefik) performs TLS termination and adds an `X-Org-Id` header, OR the application layer looks up the domain in a `custom_domains` table.
- The system MUST reject requests for unregistered domains.
- Routing MUST NOT introduce measurable latency (domain → org lookup should be cached in Redis).

### CD-04: OIDC Issuer per Domain (CRITICAL)

- When a custom domain is active, the OIDC issuer URL MUST use the custom domain: `https://auth.acme.com` instead of `https://auth.vaultic.dev`.
- The discovery document (`/.well-known/openid-configuration`) MUST reflect the custom domain in all URLs.
- The JWKS endpoint MUST be available at the custom domain: `https://auth.acme.com/.well-known/jwks.json`.
- Tokens issued under the custom domain MUST have `iss = "https://auth.acme.com"`.
- Token validation at the custom domain MUST work (the JWKS endpoint is reachable).

### CD-05: Cookie Domain (HIGH)

- Browser SSO cookies MUST use the custom domain when active.
- Cookie name changes from `__Host-vaultic_sso` to `__Host-{sanitized_domain}_sso` (or a consistent name scoped to the domain).
- Transitioning to a custom domain MUST invalidate existing SSO sessions (the cookie domain changes).

### CD-06: SAML Endpoints (HIGH)

- SAML ACS and SP metadata endpoints MUST use the custom domain when active.
- The SP Entity ID MUST be the custom domain URL.
- Existing SAML connections MUST be updated when a custom domain is added (admin notification required).

### CD-07: Email Links (MEDIUM)

- Password reset, email verification, and invitation links MUST use the custom domain.
- The system MUST render the correct domain in email templates based on the user's org.

### CD-08: Domain Removal (MEDIUM)

- Org admins MUST be able to remove their custom domain.
- Removing a custom domain MUST revert all endpoints to the default Vaultic domain.
- The system MUST warn that removing the domain will invalidate SSO sessions and require SAML reconfiguration.
- TLS certificates MUST be cleaned up after domain removal.

---

## Out of Scope

- Multiple custom domains per org — Tier 3
- Custom domains for the admin console (admin stays on vaultic.dev) — Tier 3
- Wildcard domains — not needed
- BYO certificate (bring your own TLS cert) — Tier 3

---

## Decisions (resolved)

- [x] **Reverse proxy:** Caddy — `on_demand_tls` with an `ask` verification endpoint against Vaultic API so attackers cannot exhaust Let's Encrypt rate limits. Document Nginx/Traefik configs for self-hosters who bring their own ingress.
- [x] **Domain format:** Support any valid FQDN via CNAME (typically `auth.acme.com`), with DNS TXT ownership verification before provisioning TLS. Do not force a specific subdomain name.
- [x] **Issuer transition:** Dual-issuer grace window (30 days) — expose the new custom-domain `iss` on the custom domain while keeping the legacy issuer URL active and verifiable until the org flips an `enforce_custom_issuer` switch.
