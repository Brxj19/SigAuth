# Scenarios: Back-Channel Logout

## BCL-01: Logout Token

### Scenario: Logout token is a valid JWT
**Given** user Alice logs out of Vaultic
**When** a Logout Token is generated for client app "acme-app"
**Then** the token is signed RS256 with Vaultic's key
**And** contains: `iss`, `aud = "acme-app"`, `iat`, `jti`, `sub = alice_id`, `events` (back-channel logout event)
**And** does NOT contain a `nonce` claim

---

## BCL-02: Delivery

### Scenario: Logout token delivered to client app
**Given** acme-app has `backchannel_logout_uri = "https://acme.com/logout/callback"`
**And** Alice has an active session in acme-app
**When** Alice logs out of Vaultic
**Then** `POST https://acme.com/logout/callback` is sent with `logout_token=<JWT>`
**And** Content-Type is `application/x-www-form-urlencoded`
**And** the response is 200

### Scenario: Multiple apps receive logout tokens
**Given** Alice has sessions in acme-app, globex-app, and dev-tool
**And** all three have `backchannel_logout_uri` configured
**When** Alice logs out
**Then** all three apps receive Logout Tokens (fan-out)
**And** each token has the respective app's `client_id` as `aud`

---

## BCL-04: Logout Triggers

### Scenario: Admin deactivation triggers back-channel logout
**Given** Alice has sessions in 5 client apps
**When** an admin deactivates Alice's account
**Then** all 5 client apps receive Logout Tokens
**And** Alice's sessions and tokens in Vaultic are revoked

### Scenario: SCIM deprovisioning triggers back-channel logout
**Given** Alice's enterprise IdP sends `PATCH {"active": false}` via SCIM
**When** Alice is deactivated
**Then** all client apps with back-channel URIs receive Logout Tokens
**And** the system does not wait for SCIM response (async delivery)

### Scenario: Session timeout triggers back-channel logout
**Given** Alice has a session that timed out (idle > 60 min)
**When** the session cleanup job runs
**Then** apps from that session receive Logout Tokens

---

## BCL-05: Retry

### Scenario: Failed delivery is retried
**Given** acme-app's logout endpoint returns 503
**When** the first delivery fails
**Then** a retry is scheduled for 30 seconds later
**And** up to 2 more retries follow (30s, 2min)
**And** after 3 total failures, the delivery is logged as failed

---

## BCL-06: Replay Prevention

### Scenario: Duplicate logout token is rejected by client
**Given** a client app received Logout Token with `jti = "abc123"`
**When** the same token is replayed
**Then** the client recognizes `jti = "abc123"` as already processed
**And** rejects the duplicate (the spec recommends this, but Vaultic can't enforce client behavior)
