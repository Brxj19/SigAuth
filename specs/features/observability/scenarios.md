# Scenarios: Structured Logging & Health Checks

## OBS-01: Structured logging

### Scenario: JSON log output in production
**Given** `ENVIRONMENT=production`
**When** a request is processed
**Then** log lines are JSON objects with `timestamp`, `level`, `event`, `request_id`, and `logger` fields

### Scenario: Human-readable output in development
**Given** `ENVIRONMENT=development`
**When** a request is processed
**Then** log lines are colored, human-readable text (not JSON)

### Scenario: Request ID propagation
**Given** a request arrives with header `X-Request-Id: abc-123`
**When** the request is processed
**Then** all log lines for that request include `request_id: abc-123`
**And** the response includes header `X-Request-Id: abc-123`

### Scenario: Request ID generated when missing
**Given** a request arrives without an `X-Request-Id` header
**When** the request is processed
**Then** a UUID is generated and used as the request_id in all log lines
**And** the response includes that UUID in the `X-Request-Id` header

---

## OBS-02: Event logging

### Scenario: Login success logged
**Given** a user logs in successfully
**When** the login completes
**Then** an INFO log line is emitted with event `auth.login.success`, `user_id`, `org_id`, `client_id`, `ip_address`

### Scenario: Sensitive data not logged
**Given** a login attempt occurs
**When** the event is logged
**Then** the log line does NOT contain the password, the full JWT, or any MFA secret

### Scenario: Refresh token reuse logged as warning
**Given** a revoked refresh token is presented for exchange
**When** reuse detection triggers
**Then** a WARNING log line is emitted with event `token.refresh.reuse_detected`, `user_id`, `client_id`

---

## OBS-03: Request logging

### Scenario: Request/response logged with timing
**Given** a request to `POST /api/v1/login` completes in 150ms
**When** the response is sent
**Then** an INFO log line includes `method: POST`, `path: /api/v1/login`, `status_code: 200`, `duration_ms: 150`

### Scenario: Health check requests logged at DEBUG
**Given** a request to `GET /health` arrives
**When** the response is sent
**Then** the request is logged at DEBUG level, not INFO

---

## OBS-04: Health checks

### Scenario: Health check does not leak errors
**Given** the database is unreachable
**When** `GET /health/ready` is called
**Then** the response is `{"db": "error", "redis": "ok"}` with status 503
**And** no internal error message or connection string appears in the response
**And** the actual error is logged server-side at ERROR level

### Scenario: Liveness probe always succeeds
**Given** the application process is running (even if DB/Redis are down)
**When** `GET /health/live` is called
**Then** the response is HTTP 200 with `{"status": "ok"}`

### Scenario: Health response includes version
**Given** the application is running
**When** `GET /health` is called
**Then** the response includes `version` and `environment` fields

---

## OBS-06: Error handling

### Scenario: Unhandled exception returns generic error
**Given** an endpoint throws an unexpected Python exception
**When** the response is generated
**Then** the HTTP response is 500 with `{"error": "internal_server_error", "request_id": "..."}`
**And** the full traceback is logged at ERROR level with the same request_id
**And** no traceback appears in the HTTP response
