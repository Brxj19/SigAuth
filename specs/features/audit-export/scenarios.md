# Scenarios: Audit Log Export

## AUD-01: Audit Log API

### Scenario: Query audit logs with time range
**Given** org X has 10,000 audit events
**When** `GET /audit-logs?start_date=2026-11-01&end_date=2026-11-30&event_type=user.login.success` is called
**Then** only login success events from November are returned
**And** results are paginated with cursor-based pagination

### Scenario: Filter by actor
**Given** admin Alice performed 50 actions in the last week
**When** `GET /audit-logs?actor_id={alice_id}` is called
**Then** only Alice's 50 actions are returned

---

## AUD-02: CSV Export

### Scenario: Export audit logs as CSV
**Given** org X has 5,000 audit events in the last month
**When** `GET /audit-logs/export?format=csv&start_date=2026-11-01` is called
**Then** a CSV file is streamed with 5,000 rows
**And** the file includes a signature header for integrity verification

### Scenario: Large export runs as background job
**Given** org X has 500,000 audit events
**When** an export is requested with no filters
**Then** `202 Accepted` is returned with a `job_id`
**And** `GET /audit-logs/export/{job_id}` shows status and download URL when ready

---

## AUD-03: SIEM Integration

### Scenario: Audit events delivered to Splunk HEC
**Given** org X configured a SIEM webhook pointing to their Splunk HEC endpoint
**When** a user logs in
**Then** an audit event is delivered to Splunk in HEC format: `{"time": ..., "source": "vaultic", "sourcetype": "audit", "event": {...}}`
**And** the delivery is signed with HMAC-SHA256

### Scenario: SIEM webhook retries on failure
**Given** the SIEM endpoint returns 503
**When** delivery fails
**Then** the same retry policy as regular webhooks applies (exponential backoff, 6 attempts)

---

## AUD-04: Retention

### Scenario: Audit logs within retention are preserved
**Given** org X has 90-day retention
**And** an audit event from 60 days ago exists
**When** the purge job runs
**Then** the 60-day-old event is NOT deleted

### Scenario: Audit logs past retention are eligible for purge
**Given** org X has 90-day retention
**And** an audit event from 100 days ago exists
**When** the purge job runs
**Then** the event is deleted (or archived per the data growth policy)

---

## AUD-06: Immutability

### Scenario: Audit log deletion via SQL is blocked
**Given** an audit event exists
**When** a direct `DELETE FROM audit_log WHERE id = ?` SQL statement executes
**Then** the PostgreSQL trigger blocks the deletion and raises an error

### Scenario: Hash chain detects tampering
**Given** an exported CSV with a hash chain
**When** a row in the middle is modified
**Then** recomputing the hash chain reveals a break at the tampered row
