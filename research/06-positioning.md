# Vaultic — Target Segments & Positioning

**Last verified:** 2026-11-29  
**Status:** Synthesis of reports 01-05. This is the strategic foundation for the product spec.

---

## Target Personas (in priority order)

### Primary: The B2B SaaS builder
- **Who:** Solo founders, small engineering teams (2-10) building SaaS products
- **Stage:** Pre-seed to Series A
- **Pain:** Need auth that handles multi-tenancy, doesn't get expensive at scale, and won't lock them in
- **Current solution:** Auth0 (expensive), Clerk (framework lock-in), Keycloak (ops burden), or rolling their own
- **What they need:** Working auth in 15 minutes, orgs/roles/groups built in, enterprise SSO when their customers demand it, no per-user pricing surprise
- **Why Vaultic:** Multi-tenancy from day one, open-source (no lock-in), self-hosted or cloud, enterprise SSO at half the market price

### Secondary: The compliance-driven team
- **Who:** Teams in regulated industries (fintech, healthtech, govtech) or India-based startups under DPDPA
- **Pain:** Need self-hosted auth for data sovereignty, audit trails, and compliance
- **Current solution:** Keycloak (painful UX, ops-heavy) or building custom
- **What they need:** Self-hosted IdP that doesn't require a dedicated engineer, complete audit logs, standard protocols
- **Why Vaultic:** Modern self-hosted option, one-command Docker setup, built-in audit logging, protocol-first (not framework-first)

### Tertiary: The platform builder
- **Who:** Teams building platforms with multiple apps (like you, with RevForge + other products)
- **Pain:** Need a shared identity layer across multiple applications
- **Current solution:** Auth0 (expensive for multiple apps), or one-off auth per app
- **What they need:** One identity provider, many apps, shared users, per-app role mappings
- **Why Vaultic:** App registration with per-app role mappings and group assignments already built in

---

## Positioning Statement

> **Vaultic** is an open-source identity platform for SaaS builders who need multi-tenant auth that works out of the box, scales without per-user pricing, and deploys anywhere — your cloud, your rules.

### One-liner variants
- **For developers:** "Auth that ships with orgs, roles, and enterprise SSO — not bolted on after."
- **For founders:** "Stop paying per user for auth. Self-host Vaultic or use our cloud."
- **For compliance:** "Your identity infrastructure, on your servers, with full audit trails."

---

## Top 3 Differentiators

### 1. Multi-tenancy is native, not an add-on
Auth0 added "Organizations" as a feature. Clerk added it later. WorkOS focuses on SSO connections, not data isolation. ZITADEL built it in — and so has Vaultic.

Vaultic's data model already has: organizations, groups, roles, permissions, per-app group assignments, per-app role mappings. This is the hardest part to retrofit and Vaultic has it from the start.

### 2. Open-source, self-hosted, and it actually works
Keycloak is the incumbent self-hosted option but has a dated UI, heavy JVM, and requires ops expertise. ZITADEL is modern but AGPL-licensed (controversial for some). Ory is modular but requires assembly.

Vaultic can be the **"Gitea of identity"** — open-source (Apache 2.0 or similar permissive license), single binary or Docker Compose, runs in 5 minutes, looks modern, doesn't need an engineer to maintain.

### 3. No per-user pricing
The market is moving away from per-MAU pricing (WorkOS proved this with 1M free MAU). Vaultic's model:
- **Self-hosted:** Unlimited users, free forever (open source)
- **Cloud:** Flat monthly pricing or per-enterprise-feature pricing (SSO connections, SCIM, custom domains)

This directly addresses the #1 customer complaint about Auth0.

---

## Competitive Position Map

```
                    Cloud-only                    Self-hosted available
                        │                              │
   Consumer ────────── Auth0 ──────────────────── Keycloak ──── Enterprise
   / Simple            Clerk                       ZITADEL      / Complex
                       Stytch                    FusionAuth
                                                    Ory
                                             ┌──────────────┐
                                             │   VAULTIC     │
                                             │  (target)     │
                                             └──────────────┘
                                          Modern UX + self-hosted
                                          Multi-tenant native
                                          No per-user pricing
```

Vaultic occupies the space between "modern cloud DX" (Clerk/Auth0) and "self-hosted standards-complete" (Keycloak/ZITADEL) — combining the UX expectations of cloud with the deployment flexibility of self-hosted.

---

## What NOT to build (anti-goals)

1. **Don't build a Clerk clone** — competing on React components is a losing game against a $55M-funded team. Vaultic is protocol-first, not framework-first.
2. **Don't build an Okta clone** — workforce IAM (employee SSO, HR integration, Windows AD sync) is a different market. Stay focused on customer/developer identity.
3. **Don't build a "platform"** — no CI/CD, no feature flags, no analytics, no CMS. Vaultic does one thing: identity. It does it completely, and it integrates with everything else via standard protocols.
4. **Don't do per-MAU pricing** — the race to the bottom is already won. Compete on value (enterprise features), not on counting users.

---

## Revenue Model

| Revenue Stream | Price Point (target) | Comparable |
|---|---|---|
| Self-hosted core | Free (open source) | Keycloak, ZITADEL |
| Enterprise SSO (SAML) | $50-100/connection/month | WorkOS: $125 |
| SCIM provisioning | Included with SSO or separate add-on | WorkOS bundles it |
| Custom domains | $20-50/domain/month | Clerk charges for this |
| Managed cloud hosting | $99-499/month flat | ZITADEL cloud model |
| Priority support | $500-2000/month | FusionAuth model |
| White-label / OEM | Custom pricing | Enterprise only |

**Revenue sequence:**
1. Launch free self-hosted → build community and credibility
2. Add enterprise SSO → first revenue from B2B SaaS customers
3. Launch managed cloud → recurring revenue from teams that don't want to self-host
4. Priority support + SLA → enterprise contracts

---

## Next Step

This positioning feeds directly into the **Product Spec** — the living document that defines what Vaultic is, what it ships with at launch, and what comes after. That's the next document to write.
