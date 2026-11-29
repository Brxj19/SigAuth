# Competitive Landscape — IdP / IAM / CIAM Market

**Last verified:** 2026-11-29

## Market Overview

The IAM market is ~$26B in 2025, projected to reach ~$43B by 2030 at ~10.4% CAGR ([MarketsandMarkets](https://www.marketsandmarkets.com/Market-Reports/identity-access-management-iam-market-1168.html)). Some analysts project faster growth (13-18% CAGR) depending on scope. The US segment alone is ~$7.4B.

The market splits into three segments:
- **Workforce IAM** — employee identity (Okta, Microsoft Entra ID, Ping Identity)
- **Customer IAM (CIAM)** — user auth for apps (Auth0, Clerk, WorkOS, Stytch)
- **Developer-first auth** — embeddable auth for builders (Clerk, SuperTokens, Hanko)

Vaultic targets **CIAM + developer-first auth** — the segment where startups and SaaS builders shop.

---

## Competitor Map

### Tier 1 — Cloud-only incumbents (funded, dominant)

| Competitor | Type | Target | Founded | Funding/Status | Open Source |
|---|---|---|---|---|---|
| **Auth0** (Okta) | Cloud | Broad CIAM (B2C + B2B) | 2013 | Acquired by Okta ($6.5B, 2021) | No |
| **Clerk** | Cloud | Developer-first, React/Next.js | 2020 | $55M+ Series B | No |
| **WorkOS** | Cloud | B2B SaaS (enterprise SSO/SCIM) | 2019 | $72M Series B | No (AuthKit is free, not OSS) |
| **Stytch** | Cloud | API-first, passwordless | 2020 | $125M Series B | No |
| **Descope** | Cloud | No-code/low-code auth flows | 2022 | $53M Series A | No |
| **Frontegg** | Cloud | B2B SaaS platform | 2019 | $40M Series A | No |
| **Kinde** | Cloud | Startup-friendly, simple | 2022 | $10.7M Seed | No |

### Tier 2 — Open source / self-hosted

| Competitor | Type | Target | License | Key Strength |
|---|---|---|---|---|
| **Keycloak** | Self-hosted | Enterprise, standards-heavy | Apache 2.0 | Mature SAML, LDAP, OIDC. The "safe default." |
| **ZITADEL** | Cloud + self-hosted | Multi-tenant B2B SaaS | AGPL-3.0 | Multi-tenancy built into data model. Modern UI. |
| **Ory** (Kratos/Hydra) | Self-hosted | API-first, headless | Apache 2.0 | Modular (identity, OAuth, permissions separate). |
| **SuperTokens** | Self-hosted + cloud | Embeddable auth library | Apache 2.0 | Drop-in components, easy integration. |
| **Hanko** | Self-hosted + cloud | Passkey-first | AGPL-3.0 | Built for passwordless-first. Lightweight. |
| **Authentik** | Self-hosted | SSO gateway / IdP proxy | Custom | Good for self-hosters who want one login for all services. |
| **Casdoor** | Self-hosted | General-purpose | Apache 2.0 | UI-first, Go backend, broad protocol support. |
| **FusionAuth** | Self-hosted + cloud | Mid-market, feature-complete | Source-available (not OSS) | Full-featured, all-in-one, good docs. |

### Tier 3 — Platform-bundled (not standalone products)

| Provider | Type | Notes |
|---|---|---|
| **Firebase Auth** | Cloud (Google) | Free auth layer, limited customization, no SAML in free tier |
| **Supabase Auth** | Cloud + self-hosted | Tied to Supabase Postgres, passkey support in beta (May 2026) |
| **AWS Cognito** | Cloud (AWS) | Cheap at scale, painful DX, limited customization |
| **Microsoft Entra External ID** | Cloud (Azure) | Enterprise-grade, complex, expensive |

---

## How the Market Segments

| Segment | Leader(s) | Why they win |
|---|---|---|
| **B2C consumer apps** | Auth0, Clerk, Firebase Auth | Broad social login, passwordless, scale |
| **B2B SaaS** | WorkOS, Clerk, Frontegg | Enterprise SSO, SCIM, org management |
| **Self-hosted / compliance** | Keycloak, ZITADEL, FusionAuth | Data sovereignty, air-gapped, no vendor lock |
| **Developer experience** | Clerk, SuperTokens, Hanko | Drop-in components, quick integration |
| **Enterprise workforce** | Okta, Microsoft Entra, Ping | Mature, certified, compliance checkboxes |
| **Startup / budget** | Kinde, Supabase Auth, WorkOS free tier | Generous free tiers, simple setup |

---

## Key Observations

1. **The market is bifurcating** between cloud-managed (Clerk, WorkOS) and self-hosted (Keycloak, ZITADEL). There's room in between — a product that offers both with the same codebase.

2. **Developer experience is the new battlefield.** Auth0 won by being first with good docs. Clerk is winning by being first with great components. The next winner will make auth even more invisible.

3. **Multi-tenancy is table stakes for B2B.** ZITADEL built it into the data model; most others bolt it on. Vaultic already has multi-tenant RBAC — that's an advantage.

4. **Enterprise SSO (SAML) is the revenue unlock.** WorkOS charges $125/connection/month. Auth0 gates it behind paid tiers. This is where the money is for B2B SaaS auth.

5. **Passkeys are moving from optional to expected.** Supabase added native WebAuthn in May 2026. Clerk and Stytch support it. Provider support is still uneven (Firebase has no native passkey method). Early, good passkey support is a differentiator.

6. **Auth0 fatigue is real.** Pricing complaints, SDK churn, and Okta integration friction are driving migrations. See [04-customer-pain-points.md](04-customer-pain-points.md).

---

## Sources

- [Auth0 Alternatives in 2026: 14 CIAM Platforms Compared](https://guptadeepak.com/top-5-alternatives-to-auth0-customer-identity/)
- [WorkOS vs Auth0 vs Clerk in 2026](https://guptadeepak.com/ciam-compass/guides/workos-vs-auth0-vs-clerk/)
- [Best Authentication Providers in 2026](https://devtoollab.com/blog/best-authentication-providers)
- [The Top 11 IDaaS Providers Compared (2026)](https://skycloak.io/blog/the-top-11-identity-as-a-service-idaas-powerhouses-on-the-market/)
- [Best Open Source Identity Providers for SSO & CIAM (2026)](https://www.authgear.com/post/best-open-source-identity-providers/)
- [Open Source Authentication in 2026: Complete Comparison](https://skycloak.io/blog/open-source-authentication-comparison-2026/)
- [Best Self-Hosted Authentication Tools (2026)](https://toolradar.com/guides/best-self-hosted-authentication)
- [IAM Market Size — MarketsandMarkets](https://www.marketsandmarkets.com/Market-Reports/identity-access-management-iam-market-1168.html)
