# Feature: AI Agent Identity (Scoped Delegation Tokens)

**Status:** Draft
**Priority:** P3 (Tier 3 — scale & differentiation)
**Depends on:** Permission model rework (Tier 0), Token management, OIDC compliance

## Overview

AI agents are becoming first-class citizens in SaaS applications. When an AI coding assistant (Cursor, GitHub Copilot, Claude Code) acts on behalf of a user, it needs an identity token that:

1. Proves which user authorized the agent
2. Limits what the agent can do (scoped permissions, not full user access)
3. Is time-limited and revocable
4. Is distinguishable from a human user's token (for audit and rate limiting)

This is the OAuth2 "agent acting on behalf of user" problem. Vaultic solves it with **delegation tokens** — scoped, time-limited tokens that carry both the user's identity and the agent's identity, with permissions narrowed to what the user explicitly granted.

This feature positions Vaultic ahead of Auth0/Keycloak, which have no native agent identity support.

---

## Requirements

### AGENT-01: Agent Registration (HIGH)

- Agents MUST be registered as a special type of application:
  - `application_type = 'agent'` (vs `'web'`, `'native'`, `'spa'`)
  - Agents declare a `max_scope` — the maximum permissions they can ever receive
  - Agents have a `trust_level`: `interactive` (user approves each session), `background` (pre-approved by admin)
- Registration is via the admin console or API (same as normal app registration).

### AGENT-02: Delegation Token Issuance (HIGH)

- A user (or their application) requests a delegation token for an agent:
  ```
  POST /api/v1/auth/token
  grant_type=urn:vaultic:grant-type:delegation
  subject_token=<user's_access_token>
  subject_token_type=urn:ietf:params:oauth:token-type:access_token
  actor_client_id=<agent_client_id>
  scope=repos:read repos:write
  ```
- The system MUST validate:
  - The user's token is valid
  - The agent's `client_id` is registered and type = `agent`
  - Requested scopes are within: (user's permissions ∩ agent's max_scope ∩ requested scope)
- The returned delegation token is a JWT with:
  - `sub` = user's ID (the principal)
  - `act` = `{"sub": agent_client_id}` (the actor — RFC 8693 actor claim)
  - `scope` = narrowed permissions
  - `token_type` = `delegation`
  - Shorter `exp` than normal tokens (default: 1 hour, max: 8 hours)

### AGENT-03: Consent and Approval (HIGH)

- For `trust_level = 'interactive'` agents:
  - The user MUST see a consent screen: "Agent {name} is requesting access to: {scopes}"
  - The user MUST explicitly approve each delegation
  - Approved delegations are remembered per user+agent pair (like OAuth consent)
- For `trust_level = 'background'` agents:
  - An org admin pre-approves the agent for all users in the org
  - No per-user consent required (the admin consent covers it)
  - This is for trusted internal agents (a company's own CI bot, internal Copilot)

### AGENT-04: Delegation Token Validation (HIGH)

- Resource servers (apps that receive the delegation token) MUST be able to:
  - Identify it's a delegation token (`token_type = "delegation"` or presence of `act` claim)
  - Extract the user identity (`sub`) and the agent identity (`act.sub`)
  - Check the narrowed permissions
- The SDKs (Python, Go, JS) MUST expose the actor claim:
  ```python
  user = auth.require_auth(request)
  user.sub          # "usr_123" — the human
  user.actor        # "agent_456" — the AI agent (None for normal tokens)
  user.is_delegated # True
  ```

### AGENT-05: Audit Trail (MEDIUM)

- All actions performed with a delegation token MUST be logged with BOTH identities:
  - `actor_id` = user ID
  - `actor_type` = `agent`
  - `metadata.agent_id` = agent client_id
  - `metadata.delegation_token_jti` = token's unique ID
- The admin console MUST be able to filter audit logs by: "actions performed by agents" vs "actions performed by humans."

### AGENT-06: Revocation and Lifecycle (MEDIUM)

- Users MUST be able to revoke all delegation tokens for a specific agent.
- Admins MUST be able to revoke all delegation tokens for an agent org-wide.
- Delegation tokens MUST NOT be refreshable (short-lived only; get a new delegation when needed).
- When the underlying user token is revoked, all delegation tokens derived from it MUST also be invalidated.

### AGENT-07: Rate Limiting (MEDIUM)

- Delegation tokens SHOULD have separate (tighter) rate limits than user tokens.
- Default: 50% of the user rate limit for agent tokens.
- Rate limits are per agent+user pair (not per agent globally).
- This prevents a buggy agent from exhausting a user's rate limit.

---

## Out of Scope

- Agent-to-agent delegation (chain of delegation) — too complex for Tier 3
- Autonomous agents (agents that don't act on behalf of a user) — different model
- Agent marketplace / registry — not an identity concern
- Token exchange for external systems (RFC 8693 full implementation) — only the delegation subset

---

## Decisions (resolved)

- [x] **Grant type:** Use RFC 8693 (`urn:ietf:params:oauth:grant-type:token-exchange`) with standard `act` claim and Vaultic-specific scope attenuation rules.
- [x] **Delegation depth:** Start strictly at depth = 1 (User → Agent). Reject agent-to-sub-agent re-delegation until real demand emerges and policy semantics are proven.
- [x] **Active sessions view:** Show in a separate "Authorized Agents / Delegations" tab (not mixed into browser login sessions), with one-click revoke and clear display of agent name, granted scopes, and expiry.
- [x] **Token introspection:** Return full RFC 7662 response preserving `sub` (the user), `act` (`{"sub": "agent_id", ...}`), `scope` (attenuated), and `client_id` so resource servers know both who authorized and which agent executed.
