# Scenarios: AI Agent Identity

## AGENT-01: Registration

### Scenario: Register an AI agent application
**Given** an org admin
**When** they register an application with `application_type = "agent"`, `max_scope = "repos:read repos:write"`, `trust_level = "interactive"`
**Then** an agent application is created
**And** the agent can only ever receive `repos:read` and `repos:write` permissions (never more)

---

## AGENT-02: Delegation Token Issuance

### Scenario: User delegates to an agent with narrowed scope
**Given** user Alice has permissions `["repos:*", "orgs:read", "admin:manage"]`
**And** agent "code-assistant" has `max_scope = "repos:read repos:write"`
**When** Alice requests a delegation token with `scope = "repos:read"`
**Then** the token is issued with `scope = "repos:read"` (intersection of all three)
**And** `sub = alice_id`, `act = {"sub": "code-assistant"}`, `token_type = "delegation"`

### Scenario: Agent requests scope beyond its max
**Given** agent "code-assistant" has `max_scope = "repos:read repos:write"`
**When** a delegation is requested with `scope = "repos:read admin:manage"`
**Then** `admin:manage` is stripped (outside agent's max_scope)
**And** the token is issued with `scope = "repos:read"` only

### Scenario: User lacks requested permission
**Given** user Bob has permissions `["repos:read"]` only
**When** a delegation for `scope = "repos:read repos:write"` is requested
**Then** `repos:write` is stripped (Bob doesn't have it)
**And** the token has `scope = "repos:read"`

---

## AGENT-03: Consent

### Scenario: Interactive agent requires user consent
**Given** agent "code-assistant" has `trust_level = "interactive"`
**And** Alice has not previously approved it
**When** delegation is requested
**Then** Alice sees a consent screen: "Code Assistant wants to: Read your repositories, Write to your repositories"
**And** Alice clicks "Allow"
**And** the delegation token is issued

### Scenario: Background agent skips consent
**Given** agent "ci-bot" has `trust_level = "background"`
**And** an org admin has pre-approved it
**When** any user in the org requests delegation
**Then** the token is issued without a consent screen

### Scenario: User can revoke consent
**Given** Alice previously approved "code-assistant"
**When** she revokes the approval in her settings
**Then** the next delegation request shows the consent screen again

---

## AGENT-04: Token Validation

### Scenario: Resource server identifies delegation token
**Given** a FastAPI endpoint with Vaultic's Python SDK
**When** a request arrives with a delegation token
**Then** `user.sub = "alice_id"`, `user.actor = "code-assistant"`, `user.is_delegated = True`
**And** permission checks use the narrowed scope (not Alice's full permissions)

### Scenario: Normal token has no actor
**Given** a request with Alice's regular access token (not delegation)
**When** the SDK validates it
**Then** `user.actor = None`, `user.is_delegated = False`

---

## AGENT-05: Audit

### Scenario: Agent action logged with both identities
**Given** agent "code-assistant" acting as Alice creates a repository
**When** the audit log entry is created
**Then** it records: `actor_id = alice_id`, `actor_type = "agent"`, `metadata = {"agent_id": "code-assistant", "delegation_token_jti": "..."}`

### Scenario: Admin filters audit by agent actions
**Given** the admin opens the audit log
**When** they filter by `actor_type = "agent"`
**Then** only actions performed via delegation tokens are shown

---

## AGENT-06: Revocation

### Scenario: User revokes agent's tokens
**Given** Alice has 3 active delegation tokens for "code-assistant"
**When** Alice revokes all tokens for "code-assistant"
**Then** all 3 delegation tokens are invalidated
**And** the agent receives 401 on its next API call

### Scenario: Parent token revoked cascades to delegations
**Given** Alice's access token was used to issue 2 delegation tokens
**When** Alice's access token is revoked
**Then** both delegation tokens are also invalidated
