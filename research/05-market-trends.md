# Market Size & Trends — IAM / CIAM

**Last verified:** 2026-11-29

## Market Size

| Source | 2025 | 2030 | CAGR | Scope |
|---|---|---|---|---|
| MarketsandMarkets | $25.96B | $42.61B | 10.4% | Global IAM |
| MarketsandMarkets (US) | $7.35B | $11.1B | 8.6% | US IAM |
| Mordor Intelligence | $23.41B | $62B (2031) | 17.6% | Enterprise IAM |
| BusinessWire report | $19.5B | $75B (2035) | 13% | Broad IAM |

**Consensus:** ~$26B in 2025, growing at 10-18% CAGR depending on scope. The CIAM sub-segment (customer-facing auth, Vaultic's space) is the faster-growing piece.

---

## Key Trends

### 1. Passwordless / Passkeys are becoming default
- Chrome, Edge, Safari, Firefox all support WebAuthn Level 2 fully
- FIDO reports 93% of accounts at member companies are eligible for passkeys, but only 36% have one enrolled — massive room for growth
- Supabase added native passkey support in beta (May 2026)
- Passkey adoption reportedly surged 412% in 2025 (vendor-sourced, unverified)
- Firebase Auth still has no native passkey method — gap in a major provider

**Implication:** A new IdP that ships with production-ready passkey support stands out. Most established providers are retrofitting it.

### 2. AI agents need identity
- Machine-to-machine auth is evolving beyond client_credentials
- AI agents acting on behalf of users need scoped, time-limited tokens
- OAuth 2.0 is being extended for agent identity (early spec discussions)
- Auth0 added "agent identity" features; Clerk wrote about agent auth trends

**Implication:** Early thinking about agent identity could be a differentiator. Not table-stakes yet, but the trend is clear.

### 3. Self-hosted is making a comeback
- Data sovereignty regulations (GDPR, India's DPDPA, sector-specific)
- Cloud repatriation trend for cost control
- Security teams preferring on-premises identity infrastructure
- ZITADEL, FusionAuth, and Ory growing in this space

**Implication:** "Cloud + self-hosted from the same codebase" is a strong positioning. Keycloak proved the model but has UX debt. Vaultic can be the modern version.

### 4. Enterprise SSO (SAML) is the revenue unlock
- WorkOS built a $200M+ company primarily on enterprise SSO/SCIM
- $125/connection/month is the established price point
- Every B2B SaaS app eventually needs SAML to sell to enterprises
- It's painful to build yourself, so teams pay for it

**Implication:** SAML support isn't optional for Vaultic. It's the primary revenue feature.

### 5. Multi-tenancy is a core requirement
- B2B SaaS apps need org isolation, per-org settings, per-org SSO
- Most auth providers bolt multi-tenancy on (Auth0 "Organizations" feature)
- ZITADEL built it into the data model and it's their main differentiator
- Vaultic already has multi-tenant RBAC — this is an advantage

### 6. Compliance certifications matter for enterprise
- SOC 2 Type II is becoming minimum viable compliance
- HIPAA for healthcare, FedRAMP for government, ISO 27001 for international
- Auth0, Okta, and WorkOS have these; open-source providers don't
- For self-hosted, the customer handles their own compliance (advantage)

**Implication:** Cloud-hosted Vaultic would eventually need SOC 2. Self-hosted Vaultic inherits the customer's compliance posture — this is a selling point.

### 7. Developer experience is the acquisition channel
- Clerk grew by making auth integration take 15 minutes
- Good docs, working SDKs, and copy-paste examples drive adoption
- Developers try auth providers on side projects, then bring them to work
- This is a bottom-up sales motion, not enterprise sales

**Implication:** Vaultic needs a "0 to working auth in 15 minutes" experience. This means: great docs, SDKs for popular languages, and a hosted demo.

---

## Regulatory Drivers

| Regulation | Region | Impact on IAM |
|---|---|---|
| GDPR | EU | Drives self-hosted adoption, data residency requirements |
| DPDPA | India | New data protection law — emerging opportunity for India-based IdP |
| HIPAA | US (healthcare) | Requires audit logs, encryption, access controls |
| SOC 2 | US (enterprise) | Compliance certification expected by enterprise buyers |
| NIS2 | EU | Cybersecurity requirements for critical infrastructure |

---

## Timing Assessment

The market is favorable for a new entrant because:

1. **Auth0 fatigue** is creating a migration window
2. **Passkeys** are disrupting established auth flows — everyone is retrofitting
3. **Self-hosted demand** is growing but current options (Keycloak) have UX debt
4. **AI agent identity** is nascent — no one owns this yet
5. **India's DPDPA** creates a market for India-based, compliant auth infrastructure

The window is 12-18 months before the market consolidates further.

---

## Sources

- [IAM Market Size — MarketsandMarkets](https://www.marketsandmarkets.com/Market-Reports/identity-access-management-iam-market-1168.html)
- [IAM Market Worth $42.61B by 2030 — Yahoo Finance](https://finance.yahoo.com/news/identity-access-management-iam-market-150100037.html)
- [Enterprise IAM Market — Mordor Intelligence](https://www.mordorintelligence.com/industry-reports/enterprise-identity-and-access-management-market)
- [State of Passwordless Authentication 2026](https://mojoauth.com/data-and-research-reports/state-of-passwordless-2026/)
- [Authentication Trends 2026: Passkeys, AI Agents, and Edge — Clerk](https://clerk.com/articles/authentication-trends-in-2026-passkeys-ai-agents-and-edge-4)
- [Passkeys and WebAuthn in 2026 Deep Dive](https://ttlab.hopto.org/blog/culture/2026-05-15-passkeys-webauthn-2026-fido2-clerk-stytch-logto-supertokens-hanko-deep-dive?lang=en)
- [JavaScript Authentication in 2026 and Passkeys](https://jsgurujobs.com/blog/javascript-authentication-in-2026-and-why-passkeys-make-half-of-what-you-know-about-jwt-and-sessions-obsolete)
