# Feature: Webhooks

**Status:** Draft
**Priority:** P1 (Tier 1 — market entry)
**Depends on:** Data model rework (`webhooks`, `webhook_deliveries` tables), Observability (OBS-01 logging)

## Overview

Webhooks let client applications receive real-time notifications when things happen in Vaultic — user created, user logged in, user deleted, role changed, etc. Without webhooks, client apps must poll Vaultic's API to detect changes. This is essential for RevForge integration: when a user is created in Vaultic, RevForge needs to know immediately to provision their code forge account.

---

## Requirements

### WH-01: Webhook Registration (HIGH)

- Org admins MUST be able to register webhook endpoints via the admin console and API.
- Each webhook has:
  - `url` — HTTPS endpoint that receives events (HTTP allowed only for `localhost`)
  - `events` — list of event types to subscribe to (or `["*"]` for all)
  - `secret` — HMAC-SHA256 signing key (auto-generated, displayed once)
  - `enabled` — toggle on/off without deleting

- The system MUST validate the webhook URL is reachable on creation (send a `webhook.test` event).
- The system MUST support multiple webhooks per org.
- The system MUST support filtering webhooks by event type.

### WH-02: Event Types (HIGH)

| Event | Payload includes | Triggered when |
|---|---|---|
| `user.created` | user_id, email, org_id | New user created (any method) |
| `user.updated` | user_id, changed_fields | User profile updated |
| `user.deleted` | user_id, email, org_id | User soft-deleted |
| `user.login.success` | user_id, client_id, ip, method | Successful authentication |
| `user.login.failure` | attempted_email, ip, reason | Failed authentication |
| `user.mfa.enabled` | user_id, method | MFA enabled on account |
| `user.mfa.disabled` | user_id | MFA disabled |
| `user.password.changed` | user_id | Password updated |
| `user.password.reset` | user_id | Password reset completed |
| `user.suspended` | user_id, reason | Account suspended |
| `user.locked` | user_id, reason | Account locked (failed logins) |
| `org.updated` | org_id, changed_fields | Organization settings changed |
| `app.created` | app_id, client_id, org_id | New application registered |
| `app.deleted` | app_id, client_id | Application removed |
| `role.created` | role_id, name, org_id | New role created |
| `role.updated` | role_id, changed_fields | Role permissions changed |
| `group.membership.changed` | group_id, user_id, action (add/remove) | User added/removed from group |
| `token.revoked` | jti, user_id, reason | Token revoked |
| `webhook.test` | webhook_id | Manual test delivery |

- Each event payload MUST include: `event_type`, `event_id` (UUID), `timestamp` (ISO 8601), `org_id`, and the event-specific data.
- The system MUST NOT include secrets, tokens, or passwords in event payloads.

### WH-03: Delivery (HIGH)

- The system MUST deliver webhooks via HTTPS POST with `Content-Type: application/json`.
- The system MUST sign every delivery with HMAC-SHA256 using the webhook's secret. The signature is in the `X-Vaultic-Signature` header as `sha256={hex_digest}`.
- The system MUST include headers:
  - `X-Vaultic-Signature` — HMAC signature
  - `X-Vaultic-Event` — event type
  - `X-Vaultic-Delivery` — delivery UUID
  - `X-Vaultic-Timestamp` — Unix timestamp of signature generation
- The system MUST wait up to 10 seconds for a response.
- A delivery is successful if the endpoint returns HTTP 2xx.
- Any other status code (or timeout) is a failure.

### WH-04: Retry Policy (HIGH)

- Failed deliveries MUST be retried with exponential backoff:
  - Attempt 1: immediate
  - Attempt 2: 60 seconds
  - Attempt 3: 5 minutes
  - Attempt 4: 30 minutes
  - Attempt 5: 2 hours
  - Attempt 6: 12 hours
- After 6 failed attempts, the delivery is marked `dead`.
- If a webhook has 10+ consecutive dead deliveries, the system SHOULD auto-disable the webhook and notify the org admin.
- Retries MUST be processed by a background worker (not inline with the triggering request).

### WH-05: Delivery Logging (MEDIUM)

- Every delivery attempt MUST be logged in the `webhook_deliveries` table.
- The admin console MUST display recent deliveries for each webhook with: event type, status, HTTP response code, timestamp, and a "redeliver" button.
- Delivery payloads MUST be stored for at least 72 hours for debugging.

### WH-06: Webhook Security (MEDIUM)

- The system MUST validate that the webhook URL is not a private/internal IP address (prevent SSRF). Block: `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `127.0.0.0/8`, `169.254.0.0/16`, `::1`.
- The system MUST resolve the URL and validate the resolved IP (not just the hostname — prevents DNS rebinding).
- The system MUST enforce HTTPS for non-localhost URLs.
- The system SHOULD include a timestamp in the signature to prevent replay attacks. Recipients should reject signatures older than 5 minutes.

### WH-07: Performance (MEDIUM)

- Webhook delivery MUST NOT block the triggering request. Events are queued and delivered asynchronously.
- The system SHOULD use a dedicated background task (Celery, ARQ, or a simple asyncio worker) for delivery.
- The system MUST be able to deliver 100+ webhooks per second under load.

---

## Out of Scope

- Webhook transformations (custom payload format) — Tier 3
- Fan-out to multiple URLs per event — each webhook is a single URL
- GraphQL subscriptions — different mechanism entirely
- Webhook IP allowlisting (restricting who can receive) — Tier 2
- Event replay (re-deliver all events in a time range) — Tier 2

---

## Decisions (resolved)

- [x] **Background worker:** ARQ (Redis-backed async worker). Fits FastAPI's async codebase and existing Redis stack, survives API process restarts, avoids Celery's heavy sync/broker boilerplate.
- [x] **Fan-out vs batched:** Fan-out (1 event = 1 delivery per subscribed webhook) with a clear idempotency `event_id` and HMAC signature. Standard across Stripe, GitHub, Clerk, WorkOS.
- [x] **Per-endpoint rate limit:** Yes — concurrency cap + token-bucket limit per webhook endpoint (max 5 in-flight / 20 req/s per endpoint) plus circuit-breaking after consecutive dead deliveries.
