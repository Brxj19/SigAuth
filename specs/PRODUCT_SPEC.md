# Vaultic — Product Specification

**Version:** 0.1.0 (Draft)
**Last updated:** 2026-11-29
**Author:** Founder
**Status:** Draft — gathering feedback before feature specs

---

## 1. Vision

Vaultic is an open-source identity platform for SaaS builders. It provides multi-tenant authentication, authorization, and user management that works out of the box, scales without per-user pricing, and deploys anywhere.

**One-liner:** Auth that ships with orgs, roles, and enterprise SSO — not bolted on after.

**What Vaultic is:**
- An OIDC/OAuth2 identity provider with multi-tenant RBAC
- Self-hosted first, with an optional managed cloud offering
- Protocol-first (OIDC, SAML, SCIM) — works with any framework or language

**What Vaultic is NOT:**
- A UI component library (no `<SignIn>` components — use hosted pages + SDKs)
- A workforce IAM tool (no Windows AD sync, no HR integrations)
- A platform (no CI/CD, no feature flags, no analytics)

---

## 2. Target Users

### Primary: B2B SaaS builders
Small teams (1-10 engineers) building SaaS products who need multi-tenant auth that doesn't get expensive at scale.

### Secondary: Compliance-driven teams
Teams in regulated industries (fintech, healthtech, govtech) who need self-hosted identity infrastructure with audit trails and data sovereignty.

### Tertiary: Platform builders
Teams building multi-app platforms who need a shared identity layer across applications.

---

## 3. Product Architecture

```
┌──────────────────────────────────────────────────────────┐
│                    Vaultic Platform                       │
│                                                          │
│  ┌─────────────────┐  ┌──────────────────────────────┐  │
│  │  Admin Console   │  │     Hosted Auth Pages        │  │
│  │  (React SPA)     │  │  Login, Signup, MFA, Consent │  │
│  │  Manage orgs,    │  │  Themeable per-org           │  │
│  │  users, apps,    │  │  Mobile responsive           │  │
│  │  roles, settings │  │  Works with any framework    │  │
│  └────────┬─────────┘  └─────────────┬────────────────┘  │
│           │                          │                    │
│  ┌────────▼──────────────────────────▼────────────────┐  │
│  │              Vaultic API (FastAPI)                  │  │
│  │                                                     │  │
│  │  Auth      │ Users    │ Orgs     │ Apps    │ Admin  │  │
│  │  OIDC/OAuth│ CRUD     │ Multi-   │ Client  │ Audit  │  │
│  │  SAML      │ Groups   │ tenant   │ Reg     │ Logs   │  │
│  │  SCIM      │ Roles    │ Settings │ Secrets │ Config │  │
│  │  Webhooks  │ MFA      │ Billing  │ Scopes  │ Health │  │
│  └─────────────────────────────────────────────────────┘  │
│           │                          │                    │
│  ┌────────▼────────┐  ┌─────────────▼────────────────┐  │
│  │   PostgreSQL    │  │   Redis                      │  │
│  │   (data)        │  │   (sessions, rate limits,    │  │
│  │                 │  │    tokens, cache)             │  │
│  └─────────────────┘  └──────────────────────────────┘  │
└──────────────────────────────────────────────────────────┘
         │
         │  OIDC / SAML / SCIM
         ▼
┌─────────────────────┐
│  Developer's App    │
│  (any framework)    │
│  Uses Vaultic SDK   │
│  or standard OIDC   │
│  client library     │
└─────────────────────┘
```

---

## 4. Feature Tiers

Features are organized by launch priority. Each tier has a detailed spec in `specs/features/`.

### Tier 0 — Foundation (fix what exists)
*Security hardening and quality baseline. No new features, just making the existing code production-grade.*

| Feature | Spec | Status |
|---|---|---|
| Data model rework (proper tables, indexes, constraints, future-proofing) | `architecture/data-model.md` | Spec draft |
| Permission model rework (registry, hierarchy, deny rules, role inheritance, app scoping) | `architecture/data-model.md` §8 | Spec draft |
| Security hardening (CSRF, headers, rate limiting, enum fix) | `features/security-hardening/` | Spec draft |
| Test suite (unit, integration, e2e) | `features/test-suite/` | Spec draft |
| Rebrand SigAuth → Vaultic | `features/rebrand/` | Spec draft |
| OIDC compliance fixes (consent screen, prompt=none, token revocation) | `features/oidc-compliance/` | Spec draft |
| Hosted auth page polish (responsive, themeable, accessible) | `features/hosted-pages/` | Spec draft |
| Structured logging & health checks | `features/observability/` | Spec draft |
| CI/CD pipeline | `features/ci-cd/` | Spec draft |

### Tier 1 — Market Entry
*Minimum features to be a viable alternative to Auth0/Keycloak for B2B SaaS teams.*

| Feature | Spec | Status |
|---|---|---|
| Social login (Google, GitHub, Microsoft) | `features/social-login/` | Spec draft |
| SAML 2.0 (as IdP + inbound federation) | `features/saml/` | Spec draft |
| Webhooks (event delivery to client apps) | `features/webhooks/` | Spec draft |
| Passkeys / WebAuthn | `features/passkeys/` | Spec draft |
| JavaScript SDK (@vaultic/sdk) | `features/sdk-js/` | Spec draft |
| Python SDK (vaultic) | `features/sdk-python/` | Spec draft |
| Per-org branding (hosted pages) | `features/org-branding/` | Spec draft |
| Custom email templates per org | `features/email-templates/` | Spec draft |
| Developer documentation site | `features/dev-docs/` | Spec draft |

### Tier 2 — Enterprise Ready
*Features that unlock enterprise sales and revenue.*

| Feature | Spec | Status |
|---|---|---|
| SCIM 2.0 provisioning | `features/scim/` | Spec draft |
| Custom domains (per-org issuer URL) | `features/custom-domains/` | Spec draft |
| Org-level security policies (password policy, MFA enforcement, IP allowlist) | `features/org-policies/` | Spec draft |
| User import/export (CSV, SCIM bulk) | `features/user-import/` | Spec draft |
| Audit log export (CSV, SIEM webhook) | `features/audit-export/` | Spec draft |
| Go SDK (vaultic-go) | `features/sdk-go/` | Spec draft |
| React SDK (@vaultic/react) | `features/sdk-react/` | Spec draft |
| Admin dashboard analytics | `features/admin-analytics/` | Spec draft |
| Back-channel logout | `features/backchannel-logout/` | Spec draft |

### Tier 3 — Scale & Differentiation
*Features for growth, differentiation, and cloud offering.*

| Feature | Spec | Status |
|---|---|---|
| Magic link (passwordless email login) | `features/magic-link/` | Spec draft |
| SMS OTP / SMS MFA | `features/sms-auth/` | Spec draft |
| Device authorization flow (RFC 8628) | `features/device-flow/` | Spec draft |
| Dynamic client registration (RFC 7591) | `features/dynamic-registration/` | Spec draft |
| Managed cloud offering | `features/cloud-hosting/` | Spec draft |
| Kubernetes / Helm charts | `features/k8s/` | Spec draft |
| Terraform provider | `features/terraform/` | Spec draft |
| AI agent identity (scoped delegation tokens) | `features/agent-identity/` | Spec draft |
| Billing rework (proper tables, multi-currency, Stripe) | `features/billing-v2/` | Spec draft |

---

## 5. Pricing Model

| Tier | Price | What's included |
|---|---|---|
| **Self-hosted (OSS)** | Free forever | Full platform, unlimited users, community support |
| **Cloud Starter** | $0/month | Up to 10K MAU, 1 org, community support |
| **Cloud Pro** | $99/month flat | Up to 100K MAU, unlimited orgs, email support |
| **Cloud Enterprise** | Custom | Unlimited, SLA, dedicated support, custom domains |
| **Enterprise SSO add-on** | $50-100/connection/month | SAML/OIDC enterprise connections |
| **Priority support** | $500-2000/month | SLA, dedicated channel, onboarding help |

Revenue comes from enterprise features and cloud hosting, not user count.

---

## 6. Tech Stack

| Component | Technology | Why |
|---|---|---|
| Backend API | Python / FastAPI | Async, good perf, existing codebase |
| Database | PostgreSQL 16 | Reliable, mature, good JSON support |
| Cache / Sessions | Redis 7 | Fast, proven for sessions and rate limiting |
| Frontend (Admin) | React 18 / Vite | Existing codebase, broad ecosystem |
| Hosted Auth Pages | Server-rendered HTML (Jinja2 or similar) | Framework-agnostic, fast, SEO-friendly |
| Auth Protocols | OIDC, OAuth 2.0, SAML 2.0, SCIM 2.0 | Industry standards |
| Deployment | Docker / Docker Compose | Simple self-hosting |
| CI/CD | GitHub Actions | Free for open source |
| Testing | pytest (backend), Playwright (e2e) | Standard tools |

---

## 7. Quality Standards

### Testing requirements
- Every feature spec MUST have corresponding test scenarios in `scenarios.md`
- Backend code MUST have ≥80% test coverage
- Every auth flow MUST have an integration test
- Every API endpoint MUST have request/response validation tests
- E2E tests MUST cover: login, signup, MFA setup, MFA challenge, OIDC authorize flow, token refresh, logout

### Code quality
- All code MUST pass linting (ruff for Python, eslint for JS)
- All code MUST pass type checking (mypy for Python)
- No PR merges with failing tests
- Security-sensitive code MUST be reviewed against OWASP Top 10

### Documentation
- Every public API endpoint MUST be documented
- Every configuration option MUST be documented
- Breaking changes MUST be noted in CHANGELOG.md

---

## 8. Development Process

### Spec-driven development
1. **Spec** — Write the feature spec (`spec.md`, `api.md`, `scenarios.md`)
2. **Review** — Read the spec, check for gaps, refine
3. **Test** — Write test cases from `scenarios.md` (tests exist before code)
4. **Build** — Implement to pass the tests and satisfy the spec
5. **Verify** — Run all tests, manual check, update spec if anything changed

### Branching
- `main` — stable, all tests pass
- `feature/<name>` — one branch per feature spec
- PRs require passing CI before merge

### Versioning
- Semantic versioning (MAJOR.MINOR.PATCH)
- Pre-1.0: breaking changes are expected
- CHANGELOG.md tracks every release

---

## 9. RevForge Integration

Vaultic is designed to be the identity layer for RevForge and future products.

### Integration points
- RevForge authenticates users via Vaultic's OIDC flow
- RevForge organizations map to Vaultic organizations
- RevForge roles/permissions are managed via Vaultic's RBAC
- RevForge receives user lifecycle events via Vaultic webhooks

### Design constraints (for Vaultic)
- Vaultic MUST NOT have any RevForge-specific code
- Vaultic MUST work as a standalone product
- Integration happens through standard protocols (OIDC, SCIM, webhooks)
- RevForge is a _client application_ of Vaultic, not a special case

---

## 10. Decisions (resolved)

- [x] **License:** Apache 2.0 for core OSS, with enterprise/paid features in a separate `ee/` commercial module.
- [x] **Company name:** Deferred until after Tier 1 ships. Ship under "Vaultic" (`vaultic-dev` GitHub org).
- [x] **Hosted auth pages:** Server-rendered HTML (Jinja2) with minimal progressive-enhancement vanilla JS (WebAuthn, password strength, copy buttons). Zero framework bundle.
- [x] **Admin console:** Keep React 18 for Tier 0–1. Market window is 12–18 months; rewrite delays launch for zero user-visible differentiation.
- [x] **Cloud hosting:** Launch after Tier 1 + Tier 2 stability. AWS (ECS/Fargate + RDS + ElastiCache) for enterprise credibility and regional data residency. Fly.io/Railway only for a public sandbox demo.
