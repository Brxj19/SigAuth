# Scenarios: Go SDK

## SDK-GO-01: Token Validation

### Scenario: Valid token passes middleware
**Given** a Go API with `RequireAuth` middleware
**When** a request arrives with `Authorization: Bearer <valid_jwt>`
**Then** the JWT is verified against the cached JWKS
**And** `vaultic.ClaimsFromContext(ctx)` returns the user's claims

### Scenario: Expired token is rejected
**Given** a JWT with `exp` in the past
**When** the request is processed by `RequireAuth`
**Then** the response is `401 Unauthorized` with body `{"error": "token_expired"}`

### Scenario: JWKS key rotation handled transparently
**Given** the JWKS cache has key `kid_v1`
**When** a token with `kid_v2` arrives
**Then** the SDK fetches fresh JWKS, finds `kid_v2`, and validates the token

---

## SDK-GO-02: HTTP Middleware

### Scenario: RequireAuth injects claims into context
**Given** a handler wrapped with `RequireAuth`
**When** a valid token is provided
**Then** `vaultic.ClaimsFromContext(r.Context())` returns `Claims{Sub: "usr_123", Email: "alice@example.com", ...}`

### Scenario: OptionalAuth passes nil for anonymous
**Given** a handler wrapped with `OptionalAuth`
**When** no `Authorization` header is present
**Then** `vaultic.ClaimsFromContext(r.Context())` returns `nil`
**And** the handler executes normally

---

## SDK-GO-04: Permission Checking

### Scenario: Wildcard permission grants access
**Given** a route requiring `"users:read"`
**When** a token with `permissions: ["users:*"]` is provided
**Then** the request proceeds (wildcard matches)

### Scenario: Missing permission returns 403
**Given** a route requiring `"admin:manage"`
**When** a token with `permissions: ["users:read"]` is provided
**Then** the response is `403 Forbidden`

---

## SDK-GO-05: Admin API Client

### Scenario: List users returns typed structs
**Given** a `vaultic.AdminClient` with valid credentials
**When** `admin.Users.List(ctx, params)` is called
**Then** `[]vaultic.User` is returned with `ID`, `Email`, `FirstName`, `IsActive` fields

### Scenario: API error is typed
**Given** a `vaultic.AdminClient`
**When** `admin.Users.Get(ctx, "nonexistent")` returns 404
**Then** `errors.As(err, &apiErr)` succeeds with `apiErr.StatusCode == 404`
