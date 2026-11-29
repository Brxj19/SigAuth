# Scenarios: Developer Documentation

## DOCS-02: Quick Start Guide

### Scenario: Developer integrates Vaultic in under 15 minutes
**Given** a developer with Docker installed and a React app
**When** they follow the Quick Start guide
**Then** they can:
  1. Run `docker compose up` to start Vaultic
  2. Access the admin console and create an org + application
  3. Install `@vaultic/react` and add `<VaulticProvider>`
  4. Implement login/logout with `useVaultic()`
  5. See their email and name displayed after login

### Scenario: Every code snippet is copy-pasteable
**Given** any code block in the Quick Start
**When** a developer copies and pastes it into their project
**Then** it works without modification (except for placeholder values clearly marked with `YOUR_`)

---

## DOCS-03: Integration Guides

### Scenario: FastAPI guide covers token validation
**Given** a Python developer building an API
**When** they read the FastAPI integration guide
**Then** they learn how to:
  - Install the `vaultic` package
  - Configure `VaulticAuth` with their issuer and audience
  - Protect routes with `Depends(auth.require_auth)`
  - Access user claims in route handlers
  - Handle permission checks

### Scenario: React guide covers the full auth lifecycle
**Given** a React developer
**When** they read the React integration guide
**Then** they learn how to:
  - Set up `<VaulticProvider>` with their domain and clientId
  - Use `useVaultic()` for login/logout
  - Protect routes with `<ProtectedRoute>`
  - Attach access tokens to API calls
  - Handle session expiry

---

## DOCS-04: API Reference

### Scenario: API reference matches the actual API
**Given** the docs site is built
**When** the API reference is generated from `/openapi.json`
**Then** every public endpoint is documented
**And** each endpoint shows method, path, params, request/response schemas, and curl example

### Scenario: Developer finds the endpoint they need
**Given** a developer searching for "create a user"
**When** they use the docs search
**Then** they find the `POST /api/v1/admin/users` endpoint
**And** the page shows the required fields, optional fields, and an example response

---

## DOCS-05: Concept Pages

### Scenario: OIDC flow diagram is understandable
**Given** a developer reading the "Authentication Flows" concept page
**When** they look at the PKCE flow diagram
**Then** it shows: App → Vaultic /authorize → User login → Callback → Token exchange → Access token
**And** the diagram is a Mermaid sequence diagram rendered inline

---

## DOCS-06: Self-Hosting Guide

### Scenario: Self-hoster deploys Vaultic with Docker Compose
**Given** a sysadmin with a Linux server and Docker installed
**When** they follow the self-hosting guide
**Then** they can:
  1. Copy the production `docker-compose.yml`
  2. Set environment variables (database, Redis, SMTP, domain)
  3. Configure TLS (Let's Encrypt or custom cert)
  4. Run `docker compose up -d`
  5. Access the admin console and create their first org

### Scenario: Environment variable reference is complete
**Given** the self-hosting guide's environment variables page
**When** a sysadmin looks up `SMTP_HOST`
**Then** they find: description, type, default value, example, and whether it's required
