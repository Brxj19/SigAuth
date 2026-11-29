# Feature: Managed Cloud Offering

**Status:** Draft
**Priority:** P3 (Tier 3 — scale & differentiation)
**Depends on:** All Tier 0–2 features, Custom domains (Tier 2), Org policies (Tier 2)

## Overview

The managed cloud offering is Vaultic's revenue engine. While the open-source self-hosted version is free, the cloud version removes operational burden — no Docker, no Postgres, no Redis, no TLS, no upgrades. Developers sign up, create an org, and start integrating. The cloud version runs the same codebase as self-hosted, with multi-tenant infrastructure layered on top.

This is not about building a different product. It's about packaging the existing Vaultic for zero-ops consumption.

---

## Requirements

### CLOUD-01: Multi-Tenant Infrastructure (HIGH)

- The cloud MUST run a single Vaultic deployment serving all customers (shared infrastructure, logical tenant isolation).
- Tenant isolation is per-org (the same as self-hosted multi-tenancy, already built).
- Database: shared PostgreSQL cluster with per-org Row-Level Security (RLS) OR separate schemas per org.
- Redis: shared cluster with key namespacing (`{org_id}:...`).
- The system MUST prevent cross-tenant data access under all circumstances.

### CLOUD-02: Signup and Onboarding (HIGH)

- `app.vaultic.dev/signup` — self-service signup flow.
- Signup creates: a Vaultic user account, an org, and a default application.
- The onboarding wizard walks through:
  1. Name your organization
  2. Create your first application (auto-generates client_id/secret)
  3. Choose your framework (shows the right Quick Start)
  4. Copy the code snippet
- Time to first working login MUST be under 5 minutes.

### CLOUD-03: Subdomain per Org (HIGH)

- Each cloud org gets a subdomain: `{org_slug}.vaultic.dev`.
- The subdomain is the OIDC issuer URL.
- TLS is handled automatically (wildcard certificate for `*.vaultic.dev`).
- Custom domains (Tier 2) replace the subdomain when configured.

### CLOUD-04: Usage Metering (HIGH)

- The system MUST track per-org usage for billing:
  - Monthly Active Users (MAU) — unique users who authenticated at least once in the calendar month
  - Total users — count of all users in the org
  - SAML connections — count of active SAML connections
  - API calls — total API requests (for future rate limiting tiers)
- Metering MUST be near-real-time (< 5 minute lag).
- Usage data MUST be stored for 13 months (billing reconciliation).

### CLOUD-05: Billing Integration (HIGH)

- The system MUST integrate with Stripe for subscription management.
- Plans:
  - **Free**: 10K MAU, 1 org, community support
  - **Pro**: $99/month flat, 100K MAU, unlimited orgs, email support
  - **Enterprise**: custom, unlimited, SLA, dedicated support
  - **SSO add-on**: $50–100/connection/month
- The admin console MUST show current plan, usage, and a billing portal link (Stripe Customer Portal).
- Usage overages MUST trigger email notifications, not hard cutoffs (soft limits with grace period).

### CLOUD-06: Regional Deployment (MEDIUM)

- The cloud MUST support multiple regions for data residency compliance:
  - US (us-east-1)
  - EU (eu-west-1)
  - Future: APAC
- Org data MUST be stored in the selected region and NOT replicated across regions.
- The signup flow MUST ask for the region.
- Region selection is permanent (migration between regions is a manual process).

### CLOUD-07: SLA and Reliability (MEDIUM)

- Target: 99.95% uptime (4.38 hours downtime/year).
- The system MUST run across multiple availability zones.
- Database: managed PostgreSQL with automated backups and point-in-time recovery.
- Redis: managed Redis with replication.
- Zero-downtime deployments via rolling updates.

### CLOUD-08: Managed Upgrades (LOW)

- Cloud customers automatically run the latest version of Vaultic.
- Database migrations MUST be backwards-compatible (no downtime migrations).
- Feature flags MUST control rollout of new features (gradual rollout to cloud customers before self-hosted release).

---

## Out of Scope

- Dedicated infrastructure per customer (single-tenant cloud) — Enterprise Tier 3+
- SOC 2 Type II compliance — required before enterprise sales, separate initiative
- Status page (status.vaultic.dev) — separate ops concern
- Support ticketing system — use existing tools (GitHub Issues, email, Intercom)

---

## Decisions (resolved)

- [x] **Cloud provider:** AWS for production (enterprise credibility, RDS Postgres, multi-region for GDPR/DPDPA, SOC 2 path). Fly.io/Railway only for a low-cost public sandbox demo.
- [x] **Free tier limits:** 10K MAU + 1–2 orgs on Cloud Starter. Encourages teams scaling to multiple environments/orgs to upgrade to $99/mo Pro.
- [x] **Tenant isolation:** Shared Postgres + RLS for Starter/Pro, with dedicated DB/cluster option for Enterprise tier.
- [x] **Migration path:** Ship a `vaultic export` / `vaultic import` CLI bundle (versioned JSON + encrypted password hashes + orgs/roles/apps/policies, excluding ephemeral sessions). Makes "no vendor lock-in" genuinely true in both directions.
