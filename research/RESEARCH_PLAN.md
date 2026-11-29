# Vaultic — Market Research Plan

## What is market research (for us)?

Market research answers three questions before you write a single line of new code:

1. **Who exists?** — Who are the competitors, what do they offer, what do they charge?
2. **Who's unhappy?** — What do their customers complain about? What's missing?
3. **Where do we fit?** — Given 1 and 2, what should Vaultic be, for whom, at what price?

## Research areas (each gets its own report)

### 1. Competitive Landscape (`01-competitive-landscape.md`)
Map every relevant player in the IdP/IAM space.
- **What to capture per competitor:** Name, type (cloud/self-hosted/both), founding year, funding, target market, tech stack, open source or not, pricing model
- **How to find it:** Product websites, Crunchbase for funding, GitHub for open-source projects
- **Output:** A table of all competitors with key attributes

### 2. Feature Matrix (`02-feature-matrix.md`)
Compare what every competitor offers feature-by-feature.
- **What to capture:** Auth methods, protocols (OIDC, SAML, SCIM), MFA, social login, webhooks, custom domains, branding, SDKs, admin console, self-service, analytics, compliance certs
- **How to find it:** Product docs, feature/pricing pages, changelog
- **Output:** Feature comparison grid — shows where competitors overlap and where gaps exist

### 3. Pricing Analysis (`03-pricing-analysis.md`)
Understand how the market prices identity.
- **What to capture:** Free tier limits, per-MAU pricing, enterprise pricing, what's gated behind paid tiers
- **How to find it:** Pricing pages, indie hacker discussions, customer reviews mentioning cost
- **Output:** Pricing comparison table + analysis of pricing models (per-MAU vs flat vs usage-based)

### 4. Customer Pain Points (`04-customer-pain-points.md`)
What do real users hate about existing solutions?
- **What to capture:** Complaints, migration stories, feature requests, deal-breakers
- **Where to find it:** Reddit (r/webdev, r/devops, r/selfhosted), Hacker News threads, G2/Capterra reviews, GitHub issues on open-source IdPs, Twitter/X threads
- **Output:** Categorized list of pain points with frequency/severity

### 5. Market Size & Trends (`05-market-trends.md`)
How big is the opportunity and where is it going?
- **What to capture:** IAM market size, growth rate, trends (passwordless, passkeys, decentralized identity), regulatory drivers (GDPR, SOC2)
- **How to find it:** Industry reports (Gartner, Forrester summaries), blog posts from competitors, tech trend analysis
- **Output:** Market size estimate, key trends, timing assessment

### 6. Target Segments & Positioning (`06-positioning.md`)
Based on all the above, where does Vaultic fit?
- **What to decide:** Who is our primary customer? What's our wedge? How do we differentiate?
- **This is synthesis** — written after reports 01-05 are done
- **Output:** Target persona, positioning statement, top 3 differentiators

## Research principles

- **Cite sources.** Every claim needs a link or reference. "Auth0 charges $23/1K MAU" needs to point to their pricing page.
- **Date everything.** Pricing and features change. Every report gets a "Last verified" date.
- **Facts first, opinions later.** Each report starts with data, ends with analysis/takeaways.
- **Update, don't rewrite.** When something changes, update the existing report with a dated note.
