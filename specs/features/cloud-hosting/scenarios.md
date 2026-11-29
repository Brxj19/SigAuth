# Scenarios: Managed Cloud Offering

## CLOUD-02: Signup and Onboarding

### Scenario: Developer signs up and integrates in 5 minutes
**Given** a developer visits `app.vaultic.dev/signup`
**When** they enter email, password, and org name
**Then** an org is created with a default application
**And** the onboarding wizard shows framework selection
**And** they receive a working code snippet they can paste into their app

### Scenario: First application auto-generated
**Given** a new org "Acme" is created during signup
**Then** an application "Acme Default App" is created with:
  - `client_id` auto-generated
  - `redirect_uris = ["http://localhost:3000/callback"]` (development default)
  - `grant_types = ["authorization_code", "refresh_token"]`

---

## CLOUD-03: Subdomain

### Scenario: Org gets a unique subdomain
**Given** org slug is "acme"
**Then** the OIDC issuer is `https://acme.vaultic.dev`
**And** the discovery document is at `https://acme.vaultic.dev/.well-known/openid-configuration`
**And** TLS is served via the `*.vaultic.dev` wildcard cert

---

## CLOUD-04: Usage Metering

### Scenario: MAU is counted correctly
**Given** org Acme has 1,000 users
**And** 300 unique users logged in during November
**When** the billing cycle closes
**Then** Acme's MAU for November is 300

### Scenario: Same user logging in multiple times counts as 1 MAU
**Given** user Alice logs in 50 times in November
**Then** she counts as 1 MAU for November

---

## CLOUD-05: Billing

### Scenario: Free tier limits reached
**Given** org Acme is on the Free plan (10K MAU limit)
**And** they reach 10,000 MAU in a month
**When** the 10,001st user authenticates
**Then** the user is NOT blocked (soft limit)
**And** the org admin receives an email: "You've reached the Free plan limit. Upgrade to Pro."

### Scenario: Org admin views billing
**Given** org Acme is on the Pro plan
**When** the admin opens the billing page
**Then** they see: plan name, monthly cost, current MAU usage, billing period
**And** a "Manage subscription" button links to Stripe Customer Portal

---

## CLOUD-06: Regional Deployment

### Scenario: EU org data stays in EU
**Given** org Acme selected "EU (eu-west-1)" during signup
**Then** all user data, tokens, and audit logs are stored in EU infrastructure
**And** no data is replicated to US or other regions

---

## CLOUD-01: Tenant Isolation

### Scenario: Cross-tenant data access is impossible
**Given** org Acme and org Globex on the same cloud cluster
**When** Acme's admin queries users
**Then** only Acme's users are returned
**And** there is no API or SQL path to access Globex's data
