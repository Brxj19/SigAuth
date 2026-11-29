# Feature Matrix — IdP / CIAM Competitors

**Last verified:** 2026-11-29

## Authentication Methods

| Feature | Auth0 | Clerk | WorkOS | Keycloak | ZITADEL | FusionAuth | Vaultic (current) |
|---|---|---|---|---|---|---|---|
| Email + Password | Yes | Yes | Yes | Yes | Yes | Yes | **Yes** |
| Social Login (Google, GitHub, etc.) | Yes (30+) | Yes (20+) | Yes (via AuthKit) | Yes | Yes | Yes | **No** |
| Magic Link (email) | Yes | Yes | Yes | Plugin | Yes | Yes | **No** |
| SMS OTP | Yes | Yes | No | Plugin | Yes | Yes | **No** |
| Passkeys / WebAuthn | Yes | Yes | Yes | Yes | Yes | Yes | **No** |
| TOTP MFA | Yes | Yes | Yes | Yes | Yes | Yes | **Yes** |
| SMS MFA | Yes | Yes | No | Plugin | Yes | Yes | **No** |
| Recovery Codes | Yes | Yes | Yes | Yes | Yes | Yes | **Yes** |
| Biometric | Via passkeys | Via passkeys | Via passkeys | Via passkeys | Via passkeys | Via passkeys | **No** |

## Protocols & Standards

| Feature | Auth0 | Clerk | WorkOS | Keycloak | ZITADEL | FusionAuth | Vaultic (current) |
|---|---|---|---|---|---|---|---|
| OIDC (Authorization Code + PKCE) | Yes | Yes | Yes | Yes | Yes | Yes | **Yes** |
| OAuth 2.0 Client Credentials | Yes | No | No | Yes | Yes | Yes | **Yes** |
| SAML 2.0 (as IdP) | Yes | Yes | Yes | Yes | Yes | Yes (paid) | **No** |
| SAML 2.0 (inbound federation) | Yes | Yes | Yes | Yes | Yes | Yes | **No** |
| SCIM 2.0 | Yes | Yes | Yes | Plugin | Yes | Yes (paid) | **No** |
| LDAP | Yes | No | No | Yes | Yes | Yes | **No** |
| Device Authorization (RFC 8628) | Yes | No | No | Yes | Yes | Yes | **No** |
| Token Revocation (RFC 7009) | Yes | N/A | N/A | Yes | Yes | Yes | **No** |
| Dynamic Client Registration | Yes | No | No | Yes | Yes | Yes | **No** |
| Back-channel Logout | Yes | No | No | Yes | Yes | Yes | **No** |
| Pushed Authorization Requests | Yes | No | No | No | Yes | No | **No** |

## Multi-Tenancy & B2B

| Feature | Auth0 | Clerk | WorkOS | Keycloak | ZITADEL | FusionAuth | Vaultic (current) |
|---|---|---|---|---|---|---|---|
| Organizations / Tenants | Yes | Yes | Yes | Via realms | **Built-in** | Yes | **Yes (built-in)** |
| Per-org SSO connections | Yes | Yes | Yes | Per realm | Yes | Yes | **No** |
| Per-org branding | Yes | Yes | No | Per realm | Yes | Yes | **No** |
| Per-org MFA policy | Yes | Yes | No | Per realm | Yes | Yes | **No** |
| Org invitations | Yes | Yes | Yes | Custom | Yes | Yes | **Yes** |
| Org-level roles & permissions | Yes | Yes | No | Per realm | Yes | Yes | **Yes** |
| App-level role mapping | Custom | No | No | Yes | Yes | Custom | **Yes** |
| Group-based access | Yes | No | No | Yes | Yes | Yes | **Yes** |

## User Management

| Feature | Auth0 | Clerk | WorkOS | Keycloak | ZITADEL | FusionAuth | Vaultic (current) |
|---|---|---|---|---|---|---|---|
| Admin console | Yes | Yes | No (use API) | Yes | Yes | Yes | **Yes** |
| User import (CSV/SCIM) | Yes | Yes | SCIM | Yes | SCIM | Yes | **No** |
| User export | Yes | Yes | Yes | Yes | Yes | Yes | **No** |
| Self-service profile edit | Yes | Yes (components) | Via AuthKit | Yes | Yes | Yes | **Partial** |
| Password policy config | Yes | Yes | No | Yes | Yes | Yes | **Limited** |
| Account lockout | Yes | Yes | Yes | Yes | Yes | Yes | **Yes** |
| Session management | Yes | Yes | No | Yes | Yes | Yes | **Yes** |
| Audit logs | Yes | Yes | Yes | Yes | Yes | Yes | **Yes** |
| Webhooks | Yes | Yes | Yes | Yes | Yes | Yes | **No** |

## Developer Experience

| Feature | Auth0 | Clerk | WorkOS | Keycloak | ZITADEL | FusionAuth | Vaultic (current) |
|---|---|---|---|---|---|---|---|
| SDKs (JS, Python, Go, etc.) | 10+ | 5+ (JS-focused) | 5+ | Community | 5+ | 10+ | **None** |
| Prebuilt UI components | Universal Login | Yes (excellent) | AuthKit | Themes | Login UI | Themes | **Server-rendered** |
| Developer docs | Good (sprawling) | Excellent | Good | Good | Good | Excellent | **API docs only** |
| CLI tool | No | Yes | Yes | Yes (kcadm) | Yes | No | **No** |
| Quickstart guides | Yes | Yes | Yes | Yes | Yes | Yes | **No** |
| Terraform provider | Yes | Community | Yes | Yes | Yes | Yes | **No** |

## Deployment & Operations

| Feature | Auth0 | Clerk | WorkOS | Keycloak | ZITADEL | FusionAuth | Vaultic (current) |
|---|---|---|---|---|---|---|---|
| Cloud hosted | Yes | Yes | Yes | Third-party | Yes | Yes | **No** |
| Self-hosted | No | No | No | Yes | Yes | Yes | **Yes** |
| Docker Compose setup | N/A | N/A | N/A | Yes | Yes | Yes | **Yes** |
| Kubernetes / Helm | N/A | N/A | N/A | Yes | Yes | Yes | **No** |
| Custom domains | Yes | Yes (paid) | Yes | Yes | Yes | Yes | **No** |
| Multi-region | Yes | Yes | Yes | Manual | Manual | Yes | **No** |

## Billing & Monetization (for SaaS use)

| Feature | Auth0 | Clerk | WorkOS | Keycloak | ZITADEL | FusionAuth | Vaultic (current) |
|---|---|---|---|---|---|---|---|
| Built-in billing | No | No | No | No | No | No | **Yes (basic)** |
| Plan tiers | Via pricing page | Via pricing page | Via pricing page | N/A | Via pricing page | Via pricing page | **Yes** |
| Payment integration | N/A | N/A | N/A | N/A | N/A | N/A | **Razorpay (demo)** |

---

## Gap Analysis — Where Vaultic Stands

### What Vaultic already has that matters
- Multi-tenant RBAC with orgs, groups, roles, permissions (matches ZITADEL, beats Clerk/WorkOS)
- OIDC Authorization Code + PKCE (correct implementation)
- Refresh token rotation with reuse detection (security best practice)
- TOTP MFA with recovery codes
- Client credentials grant (M2M auth)
- Audit logging
- Self-hosted deployment
- Built-in billing/subscription system (unique — no competitor has this in the IdP itself)

### Critical gaps to close (Phase 1-2)
- Social login (Google, GitHub, Microsoft minimum)
- SAML 2.0 (enterprise revenue unlock)
- SCIM 2.0 (enterprise requirement)
- Webhooks (integration requirement)
- Passkeys / WebAuthn (market trend)
- SDKs (at least JavaScript, Python, Go)
- Consent screen (OIDC compliance)

### Gaps that can wait (Phase 3+)
- Magic link / passwordless email
- SMS OTP / SMS MFA
- LDAP
- Device authorization flow
- Dynamic client registration
- Terraform provider
- Kubernetes / Helm charts
