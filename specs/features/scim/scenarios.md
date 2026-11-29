# Scenarios: SCIM 2.0 Provisioning

## SCIM-01: User Endpoints

### Scenario: Create a user via SCIM
**Given** an IdP sends `POST /scim/v2/Users` with `userName = "alice@corp.com"`, `name.givenName = "Alice"`
**When** the request is authenticated with a valid SCIM token for org X
**Then** a new user is created in org X with email `alice@corp.com`
**And** the response is `201 Created` with the SCIM User representation including `id` (Vaultic UUID)

### Scenario: List users with filter
**Given** org X has 50 users
**When** `GET /scim/v2/Users?filter=userName eq "alice@corp.com"` is called
**Then** the response contains 1 user matching Alice
**And** `totalResults = 1`, `startIndex = 1`, `itemsPerPage = 1`

### Scenario: Update user via PATCH
**Given** user Alice exists in org X
**When** `PATCH /scim/v2/Users/{id}` with `{"name": {"familyName": "Smith"}}` is sent
**Then** Alice's last_name is updated to "Smith"
**And** an audit event is logged

---

## SCIM-06: Deprovisioning

### Scenario: Deactivate user via SCIM
**Given** user Alice is active in org X with 3 active sessions
**When** `PATCH /scim/v2/Users/{id}` with `{"active": false}` is sent
**Then** Alice's `is_active` is set to `false`
**And** all 3 sessions are revoked
**And** all active tokens for Alice are revoked
**And** an audit event `user.deactivated` is logged

### Scenario: DELETE soft-deactivates, does not hard-delete
**Given** user Bob is active in org X
**When** `DELETE /scim/v2/Users/{id}` is sent
**Then** Bob's `is_active` is set to `false` (soft delete)
**And** Bob's data is preserved in the database
**And** the response is `204 No Content`

### Scenario: Reactivate user via SCIM
**Given** user Alice was deactivated via SCIM
**When** `PATCH /scim/v2/Users/{id}` with `{"active": true}` is sent
**Then** Alice's `is_active` is set to `true`
**And** Alice can log in again

---

## SCIM-03: Group Sync

### Scenario: Create a group via SCIM
**Given** `POST /scim/v2/Groups` with `displayName = "Engineering"` and 3 member refs
**When** the request is processed
**Then** a group "Engineering" is created in the org
**And** 3 users are added as members

### Scenario: Add member to group via PATCH
**Given** group "Engineering" exists with 5 members
**When** `PATCH /scim/v2/Groups/{id}` adds user Charlie to `members`
**Then** Charlie is added to the group
**And** the group now has 6 members

---

## SCIM-07: Conflict Handling

### Scenario: SCIM CREATE links existing user without external ID
**Given** user `alice@corp.com` already exists in org X (created via password signup)
**And** Alice has no SCIM external ID
**When** `POST /scim/v2/Users` arrives with `userName = "alice@corp.com"` and `externalId = "okta_123"`
**Then** Alice is linked with `externalId = "okta_123"` (not duplicated)
**And** the response is `200 OK` (not 201)

### Scenario: SCIM CREATE conflicts with different external ID
**Given** user `alice@corp.com` exists with `externalId = "azure_456"`
**When** `POST /scim/v2/Users` arrives with `userName = "alice@corp.com"` and `externalId = "okta_123"`
**Then** the response is `409 Conflict` with detail "User already provisioned by another identity provider"

---

## SCIM-05: Authentication

### Scenario: Invalid SCIM token is rejected
**Given** a request to `/scim/v2/Users` with an expired or invalid Bearer token
**When** the request is processed
**Then** the response is `401 Unauthorized`
**And** no user data is exposed

### Scenario: SCIM token is scoped to one org
**Given** org X's SCIM token
**When** the token is used to query `/scim/v2/Users`
**Then** only users from org X are returned (never cross-org)
