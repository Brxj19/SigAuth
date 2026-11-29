# Feature: Admin Dashboard Analytics

**Status:** Draft
**Priority:** P2 (Tier 2 — enterprise ready)
**Depends on:** Data model rework (audit_log partitioning), Observability (OBS-01)

## Overview

The admin console currently shows raw lists of users, apps, and roles. It has no aggregated view of what's happening — how many users are active, login trends, MFA adoption, failed login spikes. Admin analytics transforms the audit_log data into actionable dashboards that help org admins and Vaultic super admins understand their identity infrastructure.

This is not a full analytics product. It's a focused set of identity-relevant metrics that answer the questions admins actually ask.

---

## Requirements

### DASH-01: Org Dashboard (HIGH)

Each org admin MUST see a dashboard with:

| Metric | Visualization | Source |
|---|---|---|
| Active users (30d) | Big number + trend | Users with login in last 30 days |
| Total users | Big number | User count in org |
| Logins today | Big number + sparkline | audit_log `user.login.success` |
| Failed logins today | Big number (red if > threshold) | audit_log `user.login.failure` |
| MFA adoption | Percentage + progress bar | Users with MFA / total users |
| Signups this week | Bar chart (daily) | audit_log `user.created` |
| Login methods | Pie chart | Password vs Social vs SAML vs Passkey |
| Top applications | Table (top 5 by login count) | audit_log grouped by client_id |

- Metrics MUST be scoped to the admin's org (never cross-org).
- Dashboard MUST load within 2 seconds (pre-aggregated, not computed on demand).

### DASH-02: Super Admin Dashboard (HIGH)

The Vaultic super admin MUST see a platform-level dashboard with:

| Metric | Source |
|---|---|
| Total organizations | Org count |
| Total users (all orgs) | User count |
| Active orgs (30d) | Orgs with at least 1 login in 30 days |
| Total logins (today, this week, this month) | audit_log |
| Orgs by size (distribution) | Histogram |
| Health: DB connections, Redis memory, API latency p99 | Health endpoints / metrics |

### DASH-03: Pre-Aggregation (HIGH)

- Raw audit_log queries for dashboard metrics are too slow on large datasets.
- The system MUST maintain pre-aggregated metrics in a `dashboard_metrics` table:

| Column | Type |
|---|---|
| `org_id` | UUID |
| `metric_type` | TEXT (e.g., "login_count", "signup_count") |
| `period` | TEXT (e.g., "day", "week", "month") |
| `period_start` | TIMESTAMP |
| `value` | BIGINT |
| `metadata` | JSONB (breakdowns by method, app, etc.) |

- A background job MUST aggregate metrics hourly (for today) and nightly (for completed days).
- The dashboard API reads from `dashboard_metrics`, not from `audit_log` directly.
- Historical metrics MUST be retained for 13 months (year-over-year comparison).

### DASH-04: Dashboard API (MEDIUM)

- `GET /api/v1/admin/orgs/{org_id}/dashboard` — returns all org dashboard metrics.
- `GET /api/v1/admin/orgs/{org_id}/dashboard/logins?period=7d` — time-series login data.
- `GET /api/v1/admin/orgs/{org_id}/dashboard/users?metric=active&period=30d` — active user count.
- `GET /api/v1/admin/dashboard` — super admin platform-level dashboard.
- All endpoints MUST support time-range parameters.

### DASH-05: Trend Alerts (LOW)

- The system SHOULD detect anomalies and show alerts on the dashboard:
  - Failed login spike (> 3x the daily average)
  - New device logins spike
  - User lockout surge
- Alerts are informational (dashboard badges), not notifications. Notification-based alerting is Tier 3.

---

## Out of Scope

- Real-time streaming dashboard (live WebSocket updates) — Tier 3
- Custom metric definitions (admin creates their own metrics) — Tier 3
- Embeddable analytics (iframe the dashboard into the customer's app) — Tier 3
- Revenue / billing analytics — separate from identity analytics
- User session replay / activity timeline — Tier 3

---

## Decisions (resolved)

- [x] **Aggregation:** Dedicated `dashboard_metrics` (hourly/daily rollup) table updated incrementally by ARQ cron. Survives audit_log partition archival (materialized views lose history once old partitions are detached) and supports fast per-org queries.
- [x] **Dashboard UI:** React page inside the existing admin SPA — consistent navigation, auth, RBAC, zero extra deployment artifact.
- [x] **Trend detection:** Skip statistical anomaly detection in Tier 2. Ship clear period-over-period deltas (`+12% vs last 7d`) and simple threshold alerts (failed-login spike) first.
