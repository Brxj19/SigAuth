# Scenarios: Admin Dashboard Analytics

## DASH-01: Org Dashboard

### Scenario: Org admin views dashboard
**Given** org X has 500 users, 300 active in the last 30 days, 15% with MFA
**When** the org admin opens the dashboard
**Then** they see: "500 total users", "300 active (30d)", "15% MFA adoption"
**And** a sparkline shows today's login count
**And** top 5 applications are listed by login volume

### Scenario: Failed login spike is highlighted
**Given** org X averages 10 failed logins per day
**And** today there have been 45 failed logins
**When** the dashboard loads
**Then** the "Failed logins" card is highlighted in red
**And** a badge shows "4.5x above average"

---

## DASH-02: Super Admin Dashboard

### Scenario: Super admin views platform metrics
**Given** the platform has 50 orgs, 10,000 total users
**When** the super admin opens the platform dashboard
**Then** they see: 50 orgs, 10,000 users, 35 active orgs (30d)
**And** a histogram shows org size distribution

---

## DASH-03: Pre-Aggregation

### Scenario: Dashboard loads from pre-aggregated data
**Given** the aggregation job ran at midnight
**When** the org admin opens the dashboard at 9am
**Then** yesterday's metrics are from `dashboard_metrics` (instant)
**And** today's partial metrics are aggregated from the last hourly run
**And** the dashboard loads in under 2 seconds

### Scenario: Aggregation job fills historical gaps
**Given** the aggregation job was down for 2 days
**When** it runs again
**Then** it backfills the missing 2 days of metrics from audit_log
**And** the dashboard shows complete data for those days

---

## DASH-04: Dashboard API

### Scenario: Query login time series
**Given** org X had logins over the past 7 days
**When** `GET /dashboard/logins?period=7d` is called
**Then** the response contains 7 data points (one per day)
**And** each point has: `date`, `total_logins`, `failed_logins`, `unique_users`

### Scenario: Dashboard is org-scoped
**Given** org X's admin queries the dashboard
**Then** only org X's data is returned
**And** no data from other orgs is visible
