# Feature: Audit Log Export

**Status:** Draft
**Priority:** P2 (Tier 2 — enterprise ready)
**Depends on:** Data model rework (audit_log partitioning), Observability (OBS-01), Webhooks (Tier 1)

## Overview

Compliance-driven customers (fintech, healthtech, govtech) need their audit logs outside of Vaultic — in their SIEM (Splunk, Datadog, Elastic), their data warehouse, or as CSV files for auditors. The audit_log table already captures events; this feature makes them accessible and exportable.

---

## Requirements

### AUD-01: Audit Log API (HIGH)

- `GET /api/v1/admin/orgs/{org_id}/audit-logs` — paginated list with filters.
- Supported filters:
  - `event_type` — exact match or comma-separated list
  - `actor_id` — filter by who performed the action
  - `resource_type` — filter by what was affected (user, role, app, etc.)
  - `resource_id` — filter by specific resource
  - `start_date` / `end_date` — time range (ISO 8601)
  - `ip_address` — filter by source IP
- Pagination: cursor-based (not offset — audit logs are append-only, offset breaks on inserts).
- Default page size: 50. Maximum: 200.
- Results MUST be ordered by `created_at DESC` (newest first).

### AUD-02: CSV Export (HIGH)

- `GET /api/v1/admin/orgs/{org_id}/audit-logs/export?format=csv` — full export with the same filters.
- Columns: `id`, `timestamp`, `event_type`, `actor_id`, `actor_type`, `actor_email`, `resource_type`, `resource_id`, `ip_address`, `metadata`.
- Exports MUST be streamed for large datasets.
- Exports over 100,000 rows MUST be processed as a background job (return a job ID and download URL when ready).
- Export files MUST be signed (HMAC) so recipients can verify integrity.

### AUD-03: SIEM Webhook Integration (HIGH)

- Orgs MUST be able to configure a SIEM webhook that receives audit events in real-time.
- This reuses the webhook infrastructure (Tier 1) but with a dedicated audit event stream.
- Event types: all audit events matching configured filters (or all if no filter).
- The payload format MUST be compatible with common SIEM inputs:
  - **Splunk HEC** format: JSON with `time`, `source`, `sourcetype`, `event` fields
  - **Generic JSON** format: flat JSON object with all audit fields
- The org admin configures which format in the webhook settings.
- SIEM webhooks MUST support the same delivery guarantees as regular webhooks (retry, signing).

### AUD-04: Log Retention Policy (MEDIUM)

- Each org MUST be able to configure their audit log retention period.
- Options: 30 days, 90 days, 1 year, 2 years, unlimited.
- The system MUST NOT delete audit logs before the retention period expires.
- When the retention period expires, logs are eligible for the purge job (defined in data-model.md §7).
- Self-hosted instances SHOULD be able to set a global retention override.
- Compliance note: some regulations (SOX, HIPAA) require 7-year retention — unlimited is the safe default for enterprise plans.

### AUD-05: Admin Console UI (MEDIUM)

- The admin console MUST display an audit log viewer with:
  - Searchable, filterable table
  - Expandable row detail (full metadata JSON)
  - Quick filters: "Login events", "User changes", "Admin actions"
  - Export button (CSV download)
- The viewer MUST support time-range selection (date picker).
- Large result sets MUST use virtual scrolling (not load 10,000 rows into DOM).

### AUD-06: Immutability Guarantees (MEDIUM)

- Audit logs MUST be append-only. The API MUST NOT expose update or delete endpoints for audit records.
- The PostgreSQL trigger protecting audit_log immutability (from data-model.md §6) MUST remain in place.
- Export files MUST include a hash chain: each row's hash includes the previous row's hash, creating a tamper-evident chain. Breaks in the chain indicate deletion or modification.

---

## Out of Scope

- Real-time streaming (WebSocket or SSE audit feed) — Tier 3
- S3/GCS export (write audit logs directly to cloud storage) — Tier 3
- SIEM agent integration (Fluentd, Filebeat) — out of scope; use the webhook or export
- Compliance report generation (SOC 2 audit report format) — Tier 3

---

## Decisions (resolved)

- [x] **Hash chain:** HMAC-SHA-256 with a dedicated server-side `AUDIT_CHAIN_SECRET` (rotated via key ID `kid` stored per row). Plain SHA-256 allows anyone with DB write access to rewrite the chain; HMAC requires possessing the off-DB secret.
- [x] **SIEM webhook delivery:** Yes, separate destination type/queue with higher batching/throughput, dedicated retry/backoff policy, and standardized formats (CEF / JSON lines / Datadog / Splunk HEC) so SIEM bursts never delay user-lifecycle webhooks.
- [x] **Legal hold:** Yes — a `legal_hold: bool` flag on `organizations` checked by retention/purge jobs (skips detaching/deleting partitions or rows for orgs under hold). Tiny cost, high enterprise compliance value.
