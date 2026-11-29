# Feature: SCIM 2.0 Provisioning

**Status:** Draft
**Priority:** P2 (Tier 2 — enterprise ready)
**Depends on:** Data model rework, Permission model rework, SAML 2.0 (Tier 1)

## Overview

SCIM (System for Cross-domain Identity Management) 2.0 is the standard protocol for automated user provisioning and deprovisioning. When an enterprise connects their identity provider (Okta, Azure AD, Google Workspace) to Vaultic, SCIM lets them automatically:

- Create users in Vaultic when employees join the company
- Update user attributes when they change in the IdP
- Deactivate users instantly when they leave (critical for security)
- Sync groups from the IdP to Vaultic's group model

SAML handles authentication ("who are you?"). SCIM handles lifecycle ("are you still here?"). Enterprise customers expect both. Selling SAML without SCIM means manual user management, which IT teams won't accept above ~50 users.

---

## Requirements

### SCIM-01: SCIM Server Endpoints (HIGH)

The system MUST implement the SCIM 2.0 Core Schema (RFC 7643) and Protocol (RFC 7644):

| Endpoint | Method | Description |
|---|---|---|
| `/scim/v2/Users` | GET | List/filter users |
| `/scim/v2/Users` | POST | Create a user |
| `/scim/v2/Users/{id}` | GET | Get a user |
| `/scim/v2/Users/{id}` | PUT | Replace a user |
| `/scim/v2/Users/{id}` | PATCH | Update specific attributes |
| `/scim/v2/Users/{id}` | DELETE | Deactivate a user |
| `/scim/v2/Groups` | GET | List/filter groups |
| `/scim/v2/Groups` | POST | Create a group |
| `/scim/v2/Groups/{id}` | GET | Get a group |
| `/scim/v2/Groups/{id}` | PUT | Replace a group |
| `/scim/v2/Groups/{id}` | PATCH | Update group members |
| `/scim/v2/Groups/{id}` | DELETE | Delete a group |
| `/scim/v2/ServiceProviderConfig` | GET | Supported features |
| `/scim/v2/Schemas` | GET | Schema definitions |
| `/scim/v2/ResourceTypes` | GET | Resource type definitions |

- All endpoints MUST be scoped to the organization (determined by the bearer token).
- Content-Type MUST be `application/scim+json`.

### SCIM-02: User Schema (HIGH)

Vaultic MUST support the SCIM Core User schema:

| SCIM Attribute | Vaultic Field | Required |
|---|---|---|
| `userName` | `email` | Yes |
| `name.givenName` | `first_name` | No |
| `name.familyName` | `last_name` | No |
| `emails[primary].value` | `email` | Yes |
| `active` | `is_active` | Yes |
| `externalId` | stored in `user_identities` | No |
| `displayName` | `first_name + last_name` | No |

- The system MUST return the SCIM `id` as the Vaultic user UUID.
- The system MUST support the `urn:ietf:params:scim:schemas:core:2.0:User` schema.
- Enterprise extension schema (`urn:ietf:params:scim:schemas:extension:enterprise:2.0:User`) SHOULD be supported for `department`, `manager`, `organization`.

### SCIM-03: Group Schema (HIGH)

| SCIM Attribute | Vaultic Field |
|---|---|
| `displayName` | `groups.name` |
| `members` | `group_members` join table |
| `externalId` | stored in group metadata |

- Group PATCH MUST support adding and removing members via the `members` attribute.
- The system MUST handle Okta's non-standard group PUSH operations.

### SCIM-04: Filtering and Pagination (HIGH)

- The system MUST support SCIM filter syntax: `filter=userName eq "alice@example.com"`.
- Required filter operators: `eq`, `co` (contains), `sw` (starts with).
- The system MUST support pagination: `startIndex` and `count` parameters.
- Default page size: 100. Maximum: 500.
- The system MUST return `totalResults`, `startIndex`, `itemsPerPage` in list responses.

### SCIM-05: Authentication (HIGH)

- SCIM endpoints MUST be authenticated via Bearer token.
- The token is a long-lived SCIM API token generated per-org in the admin console.
- Tokens MUST be stored as SHA-256 hashes (never plaintext).
- Each org MUST be able to have multiple active SCIM tokens (for rotation).
- Tokens MUST be revocable.

### SCIM-06: Deprovisioning (HIGH)

- When the IdP sends `PATCH {"active": false}` or `DELETE`, the system MUST:
  - Set the user's `is_active = false`
  - Revoke all active sessions and tokens for that user
  - Log an audit event
- The system MUST NOT hard-delete users on SCIM DELETE (soft-deactivate only).
- Reactivation (`PATCH {"active": true}`) MUST restore the user.

### SCIM-07: Conflict Handling (MEDIUM)

- If a SCIM CREATE arrives for an email that already exists in the org:
  - If the existing user has no SCIM external ID → link them (set external ID).
  - If the existing user has a different SCIM external ID → return `409 Conflict`.
- The system MUST use `externalId` as the primary lookup key (not email) when available.

### SCIM-08: Rate Limiting (MEDIUM)

- SCIM endpoints MUST be rate-limited: 500 requests per minute per org.
- Bulk operations (Okta can send many updates during initial sync) SHOULD be supported at higher limits.
- Rate limit responses MUST include `Retry-After` header.

---

## Out of Scope

- SCIM client (Vaultic pushing to external systems) — not an identity provider concern
- SCIM bulk operations endpoint (`/Bulk`) — Tier 3
- Custom schema extensions — Tier 3
- Real-time event streaming (SCIM Events) — draft spec, not ready

---

## Decisions (resolved)

- [x] **SCIM tokens:** Dedicated `scim_tokens` table (or distinctly scoped `token_type="scim"`) bound to a single `org_id` + `identity_provider_id`, hashed at rest, shown once, rotatable. Never allow SCIM bearer tokens to access non-SCIM Admin APIs.
- [x] **SCIM path:** Use `/scim/v2/` (scoped per org via token). Enterprise IdPs (Okta, Entra ID) expect standard `/scim/v2/Users` and `/scim/v2/Groups` paths.
- [x] **Okta quirks:** Normalize in a thin SCIM PATCH adapter layer — accept both RFC 7644 path-less `value` objects and dotted paths, handle case-insensitive `op` values, support Groups push idempotently. Add Okta/Entra fixture payloads to integration tests.
