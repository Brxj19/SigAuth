# Scenarios: Rebrand SigAuth → Vaultic

## Scenario: No "SigAuth" in user-facing UI
**Given** the rebrand is complete
**When** a `grep -ri "sigauth" frontend/src/ backend/app/` is run
**Then** zero matches are returned (excluding database connection strings if DB name kept)

## Scenario: Hosted login page shows Vaultic
**Given** a user visits the hosted login page
**When** the page renders
**Then** the product name displayed is "Vaultic"
**And** no reference to "SigAuth" or "Sigmoid Analytics" appears

## Scenario: API root returns Vaultic
**Given** the backend is running
**When** `GET /` is called
**Then** the response `name` field is `"Vaultic"`

## Scenario: Browser session cookie renamed
**Given** a user logs in after the rebrand
**When** the browser session cookie is set
**Then** the cookie name is `vaultic_sso` (or `__Host-vaultic_sso` over HTTPS)

## Scenario: Docker containers renamed
**Given** `docker compose up` is run from `infra/`
**When** containers are listed
**Then** container names start with `vaultic-` not `sigauth-`

## Scenario: OpenID discovery returns Vaultic branding
**Given** the backend is running
**When** `GET /.well-known/openid-configuration` is called
**Then** the issuer URL and endpoints reference the configured ISSUER_URL (no hardcoded "sigauth")
