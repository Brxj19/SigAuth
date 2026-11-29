# Scenarios: Python SDK

## SDK-PY-01: Token Validation

### Scenario: Valid access token passes validation
**Given** a FastAPI app using `auth.require_auth`
**When** a request arrives with `Authorization: Bearer <valid_jwt>`
**Then** the JWT signature is verified against the cached JWKS
**And** `exp`, `iss`, and `aud` claims are validated
**And** the route handler receives a typed `User` object

### Scenario: Expired token is rejected
**Given** a JWT with `exp` in the past
**When** the request is processed
**Then** `HTTPException(401)` is raised with detail "Token expired"

### Scenario: Wrong audience is rejected
**Given** a JWT with `aud = "other_app"`
**And** the SDK is configured with `audience = "my_app"`
**When** the request is processed
**Then** `HTTPException(401)` is raised with detail "Invalid audience"

---

## SDK-PY-02: FastAPI Integration

### Scenario: Protected route requires authentication
**Given** a FastAPI endpoint with `Depends(auth.require_auth)`
**When** a request arrives with no `Authorization` header
**Then** `HTTPException(401)` is raised

### Scenario: Optional auth returns None for anonymous
**Given** a FastAPI endpoint with `Depends(auth.optional_auth)`
**When** a request arrives with no `Authorization` header
**Then** the route handler receives `user = None`

### Scenario: Permission check validates token claims
**Given** a FastAPI endpoint with `Depends(auth.require_permissions("users:read"))`
**When** a request arrives with a token that has `permissions: ["users:read", "users:write"]`
**Then** the request proceeds successfully

### Scenario: Missing permission is rejected
**Given** a FastAPI endpoint requiring `"admin:manage"`
**When** a request arrives with a token that has `permissions: ["users:read"]`
**Then** `HTTPException(403)` is raised with detail "Insufficient permissions"

---

## SDK-PY-03: JWKS Caching

### Scenario: JWKS keys are cached
**Given** the SDK validated a token 5 minutes ago
**When** a new token with the same `kid` arrives
**Then** no HTTP request is made to the JWKS endpoint
**And** the cached key is used for validation

### Scenario: Unknown kid triggers JWKS refresh
**Given** the JWKS cache contains key `kid_1`
**When** a token with `kid_2` arrives (key rotation happened)
**Then** the SDK fetches fresh JWKS from the server
**And** `kid_2` is found and the token is validated
**And** the cache is updated

### Scenario: JWKS refresh fails gracefully
**Given** the JWKS endpoint is unreachable
**And** the cache contains a valid key for the token's `kid`
**When** a token arrives
**Then** the cached key is used (don't fail because of a network blip)

---

## SDK-PY-05: Admin API Client

### Scenario: List users in an org
**Given** a VaulticAdmin client with a valid API key
**When** `admin.users.list(org_id="org_123")` is called
**Then** `GET /api/v1/admin/orgs/org_123/users` is called
**And** a list of `User` Pydantic models is returned

### Scenario: Create a user
**Given** a VaulticAdmin client
**When** `admin.users.create(data={"email": "new@example.com", "org_id": "org_123"})` is called
**Then** `POST /api/v1/admin/users` is called with the JSON body
**And** a `User` Pydantic model is returned

### Scenario: API error returns typed exception
**Given** a VaulticAdmin client
**When** `admin.users.get(user_id="nonexistent")` is called and the server returns 404
**Then** `VaulticAPIError` is raised with `status_code=404` and `code="not_found"`

---

## SDK-PY-06: Django Integration

### Scenario: Django backend validates Bearer token
**Given** a Django app with `VaulticBackend` in `AUTHENTICATION_BACKENDS`
**When** a request arrives with `Authorization: Bearer <valid_jwt>`
**Then** `request.user` is a Django `User` with fields populated from token claims
**And** `request.user.is_authenticated` is `True`

### Scenario: First login creates Django user
**Given** no Django user exists for `sub = "usr_456"`
**When** a valid token for `usr_456` is received
**Then** a new Django `User` is created with email and name from claims
**And** subsequent requests for `usr_456` use the existing Django user
