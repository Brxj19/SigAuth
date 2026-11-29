# Feature: Terraform Provider

**Status:** Draft
**Priority:** P3 (Tier 3 — scale & differentiation)
**Depends on:** Admin API (stable), Dynamic client registration, SCIM (Tier 2)

## Overview

A Terraform provider lets DevOps teams manage Vaultic infrastructure as code. Instead of clicking through the admin console, they define orgs, apps, roles, groups, SAML connections, and policies in `.tf` files, version them in git, and apply them with `terraform apply`. This is how enterprise teams manage identity infrastructure at scale.

**Provider:** `vaultic/vaultic` (Terraform Registry)

---

## Requirements

### TF-01: Provider Configuration (HIGH)

```hcl
terraform {
  required_providers {
    vaultic = {
      source  = "vaultic/vaultic"
      version = "~> 1.0"
    }
  }
}

provider "vaultic" {
  issuer_url = "https://auth.example.com"
  api_key    = var.vaultic_api_key
}
```

- Authentication via API key or OAuth2 client credentials.
- `issuer_url` and `api_key` MUST also be configurable via environment variables (`VAULTIC_ISSUER_URL`, `VAULTIC_API_KEY`).

### TF-02: Resources (HIGH)

| Resource | Maps to |
|---|---|
| `vaultic_organization` | Org CRUD |
| `vaultic_application` | Application CRUD |
| `vaultic_role` | Role CRUD with permissions |
| `vaultic_group` | Group CRUD with members |
| `vaultic_user` | User CRUD |
| `vaultic_saml_connection` | SAML identity provider config |
| `vaultic_social_connection` | Social login provider config |
| `vaultic_webhook` | Webhook registration |
| `vaultic_org_branding` | Org branding settings |
| `vaultic_org_policy` | Org security policy |

Each resource MUST support: create, read, update, delete, and import (from existing resources).

### TF-03: Data Sources (MEDIUM)

```hcl
data "vaultic_organization" "main" {
  slug = "acme"
}

data "vaultic_role" "admin" {
  org_id = data.vaultic_organization.main.id
  name   = "admin"
}
```

- Data sources for read-only lookups: `vaultic_organization`, `vaultic_application`, `vaultic_role`, `vaultic_user`.
- Used to reference existing resources without managing them.

### TF-04: Example Configuration (MEDIUM)

```hcl
resource "vaultic_organization" "acme" {
  name = "Acme Corp"
  slug = "acme"
}

resource "vaultic_application" "web_app" {
  org_id        = vaultic_organization.acme.id
  name          = "Acme Web App"
  redirect_uris = ["https://app.acme.com/callback"]
  grant_types   = ["authorization_code", "refresh_token"]
}

resource "vaultic_role" "editor" {
  org_id      = vaultic_organization.acme.id
  name        = "editor"
  permissions = ["docs:read", "docs:write", "comments:*"]
}

resource "vaultic_saml_connection" "okta" {
  org_id          = vaultic_organization.acme.id
  name            = "Okta SSO"
  idp_metadata_url = "https://acme.okta.com/app/xxxx/sso/saml/metadata"
  jit_provisioning = true
}
```

### TF-05: State Management (HIGH)

- The provider MUST correctly track state for all resources.
- Drift detection: `terraform plan` MUST detect changes made outside of Terraform (via admin console or API).
- Import: `terraform import vaultic_organization.acme org_uuid` MUST import existing resources into state.

### TF-06: Testing (LOW)

- The provider MUST include acceptance tests that run against a real Vaultic instance (Docker Compose for CI).
- Tests MUST cover the full lifecycle: create → read → update → delete for each resource.
- The provider MUST pass `terraform validate` and `terraform plan` without errors.

---

## Out of Scope

- Pulumi provider — Tier 3+ (can be generated from the Terraform provider via Pulumi Bridge)
- Managing individual users via Terraform (too granular — SCIM is better for user lifecycle)
- Terraform Cloud integration — works automatically since it's a standard provider

---

## Decisions (resolved)

- [x] **Implementation:** Go using HashiCorp Terraform Plugin Framework, optionally bootstrapping schema models from OpenAPI while hand-maintaining resource lifecycle/diff/secret-handling logic.
- [x] **`vaultic_user` resource:** No for general end users (use SCIM). Optionally add `vaultic_service_account` or `vaultic_bootstrap_user` only. Managing human user lifecycles in Terraform leaks PII into `.tfstate`.
- [x] **SCIM tokens & API keys:** Yes, with `Sensitive: true` and rotation triggers. Warn in docs to use encrypted remote Terraform state.
