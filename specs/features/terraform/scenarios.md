# Scenarios: Terraform Provider

## TF-01: Provider Setup

### Scenario: Provider authenticates with API key
**Given** a `.tf` file with `provider "vaultic"` and a valid API key
**When** `terraform init` runs
**Then** the provider is downloaded from the Terraform Registry
**And** `terraform plan` succeeds (authenticated to the Vaultic instance)

### Scenario: Environment variable auth
**Given** `VAULTIC_ISSUER_URL` and `VAULTIC_API_KEY` are set
**When** the provider block omits credentials
**Then** the provider reads from environment variables

---

## TF-02: Resource Lifecycle

### Scenario: Create an organization
**Given** a `vaultic_organization` resource in the config
**When** `terraform apply` runs
**Then** the org is created via the Admin API
**And** `terraform state` contains the org's UUID

### Scenario: Update a role's permissions
**Given** a `vaultic_role` resource with `permissions = ["docs:read"]`
**When** the config is changed to `permissions = ["docs:read", "docs:write"]`
**And** `terraform apply` runs
**Then** the role is updated via the API
**And** the plan shows "+1 permission"

### Scenario: Delete an application
**Given** a `vaultic_application` resource in state
**When** the resource is removed from the config and `terraform apply` runs
**Then** the application is deleted via the API
**And** the resource is removed from state

---

## TF-05: State and Drift

### Scenario: Drift detection
**Given** a `vaultic_role` with `permissions = ["docs:read"]` in Terraform state
**And** an admin added `docs:write` via the console (out-of-band)
**When** `terraform plan` runs
**Then** the plan shows: `~ permissions: ["docs:read", "docs:write"] -> ["docs:read"]`
**And** applying would revert the out-of-band change

### Scenario: Import existing resource
**Given** an org "Acme" exists (created before Terraform adoption)
**When** `terraform import vaultic_organization.acme {uuid}` runs
**Then** the org is imported into Terraform state
**And** subsequent `terraform plan` shows no changes (state matches reality)

---

## TF-04: Complete Configuration

### Scenario: Full stack provisioned from scratch
**Given** a `.tf` file defining: org, application, 3 roles, 2 groups, SAML connection, branding, policies
**When** `terraform apply` runs
**Then** all resources are created in dependency order (org first, then app/roles/groups, then SAML/branding)
**And** the Vaultic instance is fully configured and ready for user logins
