# Customer Pain Points — IdP / CIAM Market

**Last verified:** 2026-11-29

## Auth0 (the most-discussed)

Auth0 is the most common "incumbent to leave." Pain points are well-documented:

### Pricing shock
- **61% of teams** who migrated off Auth0 cited pricing as the primary trigger (vendor survey — take with a grain of salt)
- Reported 300% price hike on B2C Essentials plan
- No published pricing above 30K MAU — forces enterprise sales calls
- Per-MAU model means costs scale with success, which feels punitive

### Migration difficulty
- Password hashes can be exported (bcrypt), but it requires manual work
- Rules → Actions migration has caused confusion (conflicting EOL dates: some say Nov 2026, others Jan 2028)
- SDK rewrites (Next.js SDK v3→v4) broke existing integrations and added boilerplate

### Documentation sprawl
- "Too many documents, contradictions, difficulty finding the canonical path"
- Multiple SDK generations coexist, making it hard to know which guide to follow

### Okta acquisition friction
- Product direction shifted toward enterprise workforce identity
- Teams that just need customer auth feel they're paying for Okta's overhead

**Source:** [Auth0 Complaints Reddit Analysis](https://ssojet.com/blog/auth0-complaints-reddit-developers), [Auth0 Pricing & Support Issues](https://compile7.org/decompile/auth0-pricing-support-issues), [Migrating from Auth0 Guide](https://guptadeepak.com/ciam-compass/guides/migrating-from-auth0/)

---

## Clerk

### Positive sentiment (what people like)
- Best-in-class React/Next.js integration
- Beautiful prebuilt components
- Fast time-to-first-login

### Complaints
- **Framework lock-in** — works great with Next.js, less smooth with other stacks (Vue, Python, Go backends)
- **MRU billing confusion** — "monthly retained users" vs MAU is not intuitive; some teams find surprise charges
- **Limited customization** — prebuilt components are hard to deeply customize for unique UX requirements
- **No self-hosted option** — dealbreaker for compliance-heavy industries (healthcare, finance, government)

---

## WorkOS

### Positive sentiment
- 1M MAU free tier is extremely generous
- Best enterprise SSO/SCIM implementation
- Clean API, good docs

### Complaints
- **Per-connection pricing hurts at scale** — 100 enterprise SSO customers = $12,500/month just for SSO
- **AuthKit is new and less mature** than Auth0/Clerk for consumer auth
- **No self-hosted option**
- **Limited social login options** compared to Auth0

---

## Keycloak (open source)

### Why teams choose it
- Free, standards-complete (OIDC, SAML, LDAP)
- Self-hosted = data sovereignty
- Mature, battle-tested (Red Hat backed)

### Why teams leave it
- **Ops burden** — requires dedicated engineer to run, upgrade, and maintain
- **UI is dated** — admin console feels like enterprise Java software from 2015
- **Configuration complexity** — JSON/YAML realm exports, theming is painful
- **No multi-tenancy built in** — simulating orgs requires realm-per-tenant (doesn't scale) or custom SPI extensions
- **Performance at scale** — heavy JVM, slow cold starts, needs careful tuning

---

## General pain points across the market

### 1. Vendor lock-in (HIGH frequency)
Once you've integrated an auth provider, switching is extremely painful. Password hashes, session management, social login connections, and custom claims all need migration. This fear keeps teams on providers they've outgrown.

**Opportunity for Vaultic:** Open-source core eliminates lock-in fear. Standard protocols (OIDC, SAML) make migration possible.

### 2. Pricing scales with success (HIGH frequency)
Per-MAU pricing means auth costs grow linearly with user growth. For consumer apps with millions of users, this becomes the #2 infrastructure cost after hosting.

**Opportunity for Vaultic:** Self-hosted = unlimited users free. Cloud = flat pricing or per-enterprise-feature, not per-user.

### 3. Self-hosted options are painful to operate (MEDIUM frequency)
Keycloak works but needs an engineer. ZITADEL is newer and lighter but less mature. Ory is modular but requires assembling pieces yourself.

**Opportunity for Vaultic:** Self-hosted but with Docker Compose / Helm one-command setup and minimal ops burden. The "Gitea of identity" — it just works.

### 4. Multi-tenancy is an afterthought (MEDIUM frequency)
Most auth providers treat organizations/tenants as a secondary feature. ZITADEL is the exception. Teams building B2B SaaS apps struggle to map their org model onto the IdP's data model.

**Opportunity for Vaultic:** Multi-tenancy is already in Vaultic's core data model. Orgs, groups, roles, per-app assignments — this is ahead of most competitors.

### 5. Framework/language bias (MEDIUM frequency)
Clerk is React/Next.js-first. Stytch is JavaScript-first. Teams using Python, Go, Ruby, or mobile-first architectures feel like second-class citizens.

**Opportunity for Vaultic:** Protocol-first (OIDC/SAML), not framework-first. Works with any stack that speaks HTTP.

### 6. No passkey / passwordless in many providers (LOW but growing)
Firebase Auth has no native passkey support. Supabase just added it in beta. Auth.js calls it "experimental."

**Opportunity for Vaultic:** Ship production-ready passkey support early. Early movers here establish credibility.

---

## What makes teams switch (migration triggers)

| Trigger | Frequency | From → To |
|---|---|---|
| Price increase | Very high | Auth0 → Clerk, WorkOS, self-hosted |
| Need self-hosting | High | Auth0/Clerk → Keycloak, ZITADEL, FusionAuth |
| Need enterprise SSO | High | Firebase/Supabase → WorkOS, Auth0 |
| Better DX | Medium | Auth0 → Clerk |
| Need multi-tenancy | Medium | Keycloak → ZITADEL, custom |
| Compliance requirement | Medium | Cloud → self-hosted |
| Acquisition/merger disruption | Low | Auth0 (Okta acquisition) → anything |

---

## Sources

- [Top 10 Auth0 Complaints Developers Post on Reddit](https://ssojet.com/blog/auth0-complaints-reddit-developers)
- [Auth0 Complaints: Pricing, Support and the Okta Era](https://compile7.org/decompile/auth0-pricing-support-issues)
- [Auth0 Review 2026: Problems, Pricing & Honest Analysis](https://www.tryorbye.com/products/auth0)
- [Migrating Off Auth0: A Practitioner's Guide for 2026](https://guptadeepak.com/ciam-compass/guides/migrating-from-auth0/)
- [Leaving Auth0: What Actually Moves](https://authagonal.io/blog/leaving-auth0)
- [Auth0 Rules to Actions Migration](https://dev.to/iamdevbox/auth0-rules-to-actions-migration-code-mapping-cutover-plan-and-the-real-eol-dates-493d)
- [12 Best Auth0 Alternatives for Passwordless Authentication](https://securityboulevard.com/2026/05/12-best-auth0-alternatives-for-passwordless-authentication-in-2026/)
