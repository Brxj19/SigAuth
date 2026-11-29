# Feature: Go SDK

**Status:** Draft
**Priority:** P2 (Tier 2 — enterprise ready)
**Depends on:** OIDC compliance (Tier 0), Python SDK (Tier 1, establishes API patterns)

## Overview

Go is the second most common language for backend services after Python/Node. Many Vaultic customers building microservices, CLI tools, or infrastructure will use Go. The Go SDK provides server-side token validation, middleware for popular frameworks, and an Admin API client — the same surface as the Python SDK, but idiomatic Go.

**Module:** `github.com/vaultic-dev/vaultic-go`

---

## Requirements

### SDK-GO-01: Token Validation (HIGH)

- The SDK MUST validate JWTs locally using the JWKS endpoint.
- Validation checks: signature (RS256), `exp`, `iss`, `aud`, `nbf`.
- The SDK MUST cache JWKS keys in memory with configurable TTL (default: 1 hour).
- Unknown `kid` triggers a single JWKS refresh before rejecting.
- The SDK MUST expose validated claims as a typed `Claims` struct.

### SDK-GO-02: HTTP Middleware (HIGH)

- The SDK MUST provide `net/http`-compatible middleware:

```go
verifier := vaultic.NewTokenVerifier(vaultic.Config{
    Issuer:   "https://auth.example.com",
    Audience: "app_xxxx",
})

mux.Handle("/api/protected", verifier.RequireAuth(handler))
mux.Handle("/api/public", verifier.OptionalAuth(handler))
```

- `RequireAuth` — returns 401 if no valid token. Injects claims into `context.Context`.
- `OptionalAuth` — passes `nil` claims if no token, returns 401 on invalid tokens.
- Claims are retrieved from context via `vaultic.ClaimsFromContext(ctx)`.

### SDK-GO-03: Gin / Echo / Fiber Middleware (MEDIUM)

- The SDK MUST provide framework middleware for the top 3 Go web frameworks:
  - **Gin**: `vaultic.GinMiddleware(verifier)`
  - **Echo**: `vaultic.EchoMiddleware(verifier)`
  - **Fiber**: `vaultic.FiberMiddleware(verifier)` (Tier 3)
- Each middleware follows the framework's conventions for injecting user context.

### SDK-GO-04: Permission Checking (MEDIUM)

- The SDK MUST provide a permission checker:

```go
verifier.RequirePermissions("users:read", "org:admin")(handler)
```

- Permission claims are extracted from the token's `permissions` field.
- The SDK MUST support wildcard matching: `users:*` grants `users:read`.

### SDK-GO-05: Admin API Client (MEDIUM)

```go
admin := vaultic.NewAdminClient(vaultic.AdminConfig{
    Issuer: "https://auth.example.com",
    APIKey: "vaultic_admin_xxxx",
})

users, err := admin.Users.List(ctx, vaultic.ListUsersParams{OrgID: "org_123"})
user, err := admin.Users.Get(ctx, "usr_456")
```

- Resources: `Users`, `Orgs`, `Apps`, `Roles`, `Groups`.
- Each resource supports `List`, `Get`, `Create`, `Update`, `Delete`.
- All responses are typed structs.
- The client uses `net/http` by default (no third-party HTTP dependency).

### SDK-GO-06: Error Handling (LOW)

- The SDK MUST define typed errors:
  - `vaultic.ErrTokenExpired`
  - `vaultic.ErrInvalidSignature`
  - `vaultic.ErrInvalidAudience`
  - `vaultic.ErrInsufficientPermissions`
  - `vaultic.APIError` struct (StatusCode, Code, Message)
- Errors MUST be compatible with `errors.Is` and `errors.As`.

---

## Out of Scope

- gRPC interceptor — Tier 3
- Client-side OIDC flow in Go (server-side only) — SPAs use the JS SDK
- SCIM client in Go — Tier 3
- Webhook signature verification helper — could ship separately

---

## Decisions (resolved)

- [x] **Module path:** `github.com/vaultic-dev/vaultic-go`. Zero DNS infrastructure fragility, universally trusted by Go devs and corporate proxies.
- [x] **Minimum Go version:** Go 1.22+ (enhanced `http.ServeMux` routing ergonomics + `log/slog`).
- [x] **JWKS library:** Depend on `lestrrat-go/jwx/v2` (or `MicahParks/keyfunc` + `golang-jwt/jwt/v5`). Never hand-roll cryptographic signature/JWKS parsing in an auth SDK.
