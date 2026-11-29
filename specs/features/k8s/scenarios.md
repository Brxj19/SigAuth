# Scenarios: Kubernetes / Helm Charts

## K8S-01: Helm Install

### Scenario: Fresh install with defaults
**Given** a Kubernetes cluster with Helm 3 installed
**When** `helm install vaultic vaultic/vaultic --set config.issuerUrl=https://auth.example.com`
**Then** the following are created: Deployment (2 replicas), Service, ConfigMap, Secret, Ingress
**And** in-cluster PostgreSQL and Redis are deployed (subchart defaults)
**And** Alembic migrations run via a pre-install hook Job
**And** `GET https://auth.example.com/health` returns 200

### Scenario: Install with external database
**Given** an existing PostgreSQL cluster at `postgres.internal:5432`
**When** `helm install vaultic vaultic/vaultic --set postgresql.enabled=false --set config.databaseUrl=postgresql://...`
**Then** no in-cluster PostgreSQL is deployed
**And** Vaultic connects to the external database

---

## K8S-03: Migrations

### Scenario: Migration runs before app starts
**Given** a Helm upgrade with a new Vaultic version
**When** `helm upgrade vaultic vaultic/vaultic --set image.tag=1.2.0`
**Then** the pre-upgrade migration Job runs first
**And** new application pods start only after the migration Job succeeds

### Scenario: Migration failure blocks upgrade
**Given** a migration with a SQL error
**When** the migration Job fails (3 retries exhausted)
**Then** the Helm upgrade is marked as failed
**And** existing application pods continue running (no disruption)

---

## K8S-04: Health Probes

### Scenario: Unhealthy pod is restarted
**Given** a Vaultic pod loses its database connection
**When** `GET /health/ready` returns 503 (failure threshold exceeded)
**Then** Kubernetes removes the pod from the Service (stops receiving traffic)
**And** `GET /health/live` still returns 200 (process is alive)
**And** the pod is NOT restarted (readiness failure, not liveness failure)

### Scenario: Crashed pod is restarted
**Given** a Vaultic pod's process hangs (liveness probe fails)
**When** the liveness probe fails 3 consecutive times
**Then** Kubernetes restarts the pod

---

## K8S-05: Autoscaling

### Scenario: Traffic spike triggers scale-up
**Given** HPA is enabled with `targetCPUUtilization = 80%` and `maxReplicas = 10`
**And** current replicas = 2, CPU = 90%
**When** the HPA evaluates
**Then** replica count increases (scales up)
**And** new pods receive traffic after passing readiness probe

---

## K8S-08: Helm Tests

### Scenario: Helm test verifies deployment
**Given** `helm install` completed
**When** `helm test vaultic` runs
**Then** test pods verify: API health returns 200, DB connection succeeds, Redis connection succeeds
**And** `helm test` exits with success
