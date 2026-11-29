# Pricing Analysis — IdP / CIAM Market

**Last verified:** 2026-11-29

## Pricing Models in Use

The market uses three pricing models:

| Model | Used by | How it works |
|---|---|---|
| **Per-MAU** | Auth0, Clerk, Stytch, Descope | Pay per monthly active user. Costs scale linearly with usage. |
| **Per-connection** | WorkOS (for SSO) | Pay per enterprise SSO connection (SAML/OIDC). Users are free. |
| **Self-hosted / free core** | Keycloak, ZITADEL, Ory, SuperTokens | Free software, you pay for infrastructure + ops time. |

---

## Free Tier Comparison

| Provider | Free Tier | What's included | What's gated |
|---|---|---|---|
| **WorkOS** | 1,000,000 MAU | User management, AuthKit, social login | SSO ($125/connection), SCIM |
| **Clerk** | 50,000 MRU | All auth methods, 1 SSO connection | Overage at $0.02/user, additional SSO, custom domains |
| **Auth0** | 25,000 MAU (possibly reduced to 7,500 — conflicting) | Social login, MFA, Actions | SSO, enterprise connections, branding removal |
| **FusionAuth** | Unlimited (self-hosted Community) | Core auth, OIDC | SAML, SCIM, connectors, advanced MFA (paid tiers) |
| **Supabase Auth** | 50,000 MAU | Email/password, social, MFA | Phone auth, SSO, custom SMTP |
| **Firebase Auth** | Unlimited (phone auth: 10K/mo) | Email, social, anonymous | Phone auth overage, no SAML in free tier |
| **Kinde** | 10,500 MAU | Core auth, MFA | Enterprise SSO, custom domains |
| **ZITADEL** | Unlimited (self-hosted) | Full OIDC, SAML, SCIM, multi-tenant | Cloud pricing is per-user |
| **SuperTokens** | Unlimited (self-hosted) | Core auth, session management | Multi-tenancy, SAML (paid) |

**Observation:** WorkOS's 1M MAU free tier is an aggressive land-grab. Clerk raised to 50K in Feb 2026 in response. Free tier wars benefit Vaultic's positioning — if we go open-source core, "unlimited free" is the strongest possible tier.

---

## Paid Tier Pricing at Scale

### At ~100K MAU (typical Series A startup)

| Provider | Monthly Cost | Notes |
|---|---|---|
| **WorkOS** | ~$0 (users) + $125/SSO connection | Free user management; pay only for enterprise SSO |
| **FusionAuth** | ~$400 | Starter plan |
| **Clerk** | ~$800 | Pro plan + overage ($0.02/user over 50K) |
| **Auth0** | ~$1,200 | B2C Essentials + overage |
| **Keycloak** | ~$500-1,000 | Infrastructure cost only (AWS/GCP + ops time) |

### At ~1M MAU (growth-stage)

| Provider | Monthly Cost | Notes |
|---|---|---|
| **FusionAuth** | ~$3,000 | |
| **WorkOS** | ~$3,500 | Plus SSO connections |
| **Keycloak** | ~$5,000 | Infra + 0.5-1.0 FTE ops |
| **Clerk** | ~$5,500 | |
| **Auth0** | ~$9,500 | Before FGA and extra connections |

### Enterprise SSO specifically

| Provider | SSO Pricing | Model |
|---|---|---|
| **WorkOS** | $125/connection/month | Per connection |
| **Auth0** | Included in B2B plan ($150/mo + per-MAU) | Per MAU |
| **Clerk** | $75/connection (Pro), included (Business) | Per connection |
| **FusionAuth** | Included in paid plans | Flat |
| **ZITADEL** | Included | Free (self-hosted) |

---

## Pricing Trends

1. **Per-MAU is becoming unpopular.** Developers hate that costs scale linearly with success. WorkOS's "free users, pay for enterprise features" model resonates because it aligns cost with revenue (you charge enterprise customers, so you can afford SSO connections).

2. **SSO is the revenue center.** WorkOS makes $125/connection/month. At 50 enterprise customers, that's $6,250/month from SSO alone. This is where B2B SaaS auth providers make real money.

3. **Free tiers are racing to the top.** WorkOS went to 1M MAU free, Clerk to 50K. This compresses margins on user-count pricing and pushes revenue to enterprise features.

4. **Self-hosted is "free but not cheap."** Keycloak at 1M MAU costs ~$5K/month in infra + significant engineering time. This is the gap — a managed self-hosted option that's cheaper than cloud but doesn't need a dedicated engineer.

---

## Vaultic Pricing Implications

Based on this analysis:

- **Don't compete on per-MAU pricing.** The race to the bottom is already won by WorkOS (1M free) and Firebase (unlimited free). Competing on user count is a losing game.
- **Open-source core + paid enterprise features** is the strongest model. Unlimited users free (self-hosted). Revenue from: enterprise SSO connections, SCIM provisioning, custom domains, priority support, managed cloud hosting.
- **Target pricing:** Enterprise SSO at ~$50-100/connection/month (undercut WorkOS's $125). Managed cloud at a flat monthly rate, not per-MAU.
- **The "ZITADEL model" fits:** open-source self-hosted with multi-tenancy built in, paid cloud option, enterprise features gated.

---

## Sources

- [CIAM Pricing at 100K and 1M MAU in 2026](https://guptadeepak.com/ciam-compass/guides/ciam-pricing-at-scale-2026/)
- [Clerk Pricing Explained](https://clerk.com/articles/clerk-pricing-explained)
- [WorkOS Blog: Clerk Pricing](https://workos.com/blog/clerk-pricing)
- [Clerk Pricing 2026: Free, Pro and Business Plans](https://www.activepieces.com/blog/clerk-pricing-2026-free-pro-and-business-plans)
- [Clerk Pricing (November 2026)](https://markaicode.com/pricing/clerk-pricing/)
- [The Real Cost of Enterprise SSO](https://clerk.com/articles/the-real-cost-of-enterprise-sso-per-connection-vs-per-mau-p-3)
- [Auth0 Alternatives: 14 Platforms Compared](https://guptadeepak.com/top-5-alternatives-to-auth0-customer-identity/)
