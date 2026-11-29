# Scenarios: Dynamic Client Registration

## DCR-01: Registration

### Scenario: Register a new client with initial access token
**Given** an admin-issued initial access token
**When** `POST /api/v1/auth/register` is called with `redirect_uris`, `client_name`, and the token
**Then** a new application is created in the org
**And** the response includes `client_id`, `client_secret`, `registration_access_token`, and `registration_client_uri`

### Scenario: Open registration (dev mode)
**Given** dynamic registration is set to "open" mode
**When** `POST /api/v1/auth/register` is called with no authorization
**Then** the client is created (no token required)

### Scenario: Registration rejected without token
**Given** dynamic registration requires an initial access token (default)
**When** `POST /api/v1/auth/register` is called without a bearer token
**Then** `401 Unauthorized` is returned

---

## DCR-02: Client Management

### Scenario: Read client configuration
**Given** a dynamically registered client with `registration_access_token = "rat_xxx"`
**When** `GET /api/v1/auth/register/{client_id}` with `Authorization: Bearer rat_xxx`
**Then** the full client configuration is returned

### Scenario: Update redirect URIs
**Given** a dynamically registered client
**When** `PUT /api/v1/auth/register/{client_id}` with updated `redirect_uris`
**Then** the client's redirect URIs are updated
**And** other settings are preserved

### Scenario: Delete a dynamically registered client
**Given** a dynamically registered client
**When** `DELETE /api/v1/auth/register/{client_id}` with the registration access token
**Then** the client is deleted
**And** all tokens issued to this client are revoked

---

## DCR-03: Access Control

### Scenario: Initial access token limits registrations
**Given** an initial access token with `max_registrations = 5`
**And** 5 clients have already been registered with it
**When** a 6th registration is attempted
**Then** `403 Forbidden` is returned with "Registration limit reached"

### Scenario: Expired initial access token is rejected
**Given** an initial access token that expired yesterday
**When** a registration is attempted
**Then** `401 Unauthorized` is returned

---

## DCR-05: Metadata Validation

### Scenario: Invalid redirect URI rejected
**Given** a registration request with `redirect_uris = ["http://evil.com/callback"]` (HTTP, non-localhost)
**When** the request is processed
**Then** `400` is returned with error `invalid_client_metadata` and detail "redirect_uris must use HTTPS"

### Scenario: Inconsistent grant types and response types
**Given** a registration with `grant_types = ["client_credentials"]` and `response_types = ["code"]`
**When** the request is validated
**Then** `400` is returned because `response_type=code` requires `grant_type=authorization_code`
