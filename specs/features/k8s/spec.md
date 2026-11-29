# Feature: Kubernetes / Helm Charts

**Status:** Draft
**Priority:** P3 (Tier 3 — scale & differentiation)
**Depends on:** Docker images (Tier 0 CI/CD), Observability (OBS-01), Health checks

## Overview

Docker Compose works for small deployments, but production Kubernetes is the standard for teams running their own infrastructure at scale. A Helm chart makes Vaultic deployable in any Kubernetes cluster with `helm install vaultic vaultic/vaultic`. This is the enterprise self-hosting path — the alternative to the managed cloud.

---

## Requirements

### K8S-01: Helm Chart (HIGH)

- The system MUST provide a Helm chart published to a chart repository (GitHub Container Registry or a dedicated Helm repo).
- `helm install vaultic vaultic/vaultic` MUST deploy a working Vaultic instance with sensible defaults.
- The chart MUST include:
  - Vaultic API deployment (FastAPI backend)
  - PostgreSQL (optional, can point to external)
  - Redis (optional, can point to external)
  - Ingress resource (Nginx, Traefik, or generic)
  - ConfigMap for environment variables
  - Secret for sensitive values (database password, Redis password, JWT signing key, admin secret)
  - Service and ServiceAccount
  - PersistentVolumeClaim for logo uploads

### K8S-02: values.yaml Configuration (HIGH)

```yaml
replicaCount: 2

image:
  repository: ghcr.io/vaultic-dev/vaultic
  tag: latest

config:
  issuerUrl: "https://auth.example.com"
  databaseUrl: ""  # auto-generated if postgresql.enabled
  redisUrl: ""     # auto-generated if redis.enabled

postgresql:
  enabled: true    # deploy in-cluster Postgres (Bitnami subchart)
  auth:
    database: vaultic
    
redis:
  enabled: true    # deploy in-cluster Redis (Bitnami subchart)

ingress:
  enabled: true
  className: nginx
  hosts:
    - host: auth.example.com
      paths: ["/"]
  tls:
    - secretName: vaultic-tls
      hosts: ["auth.example.com"]

autoscaling:
  enabled: false
  minReplicas: 2
  maxReplicas: 10
  targetCPUUtilization: 80
```

- Every setting in Vaultic's `config.py` MUST be configurable via `values.yaml`.
- Secrets MUST NOT be in `values.yaml` defaults — documented as required overrides.

### K8S-03: Database Migrations (HIGH)

- The chart MUST include a Helm hook (`pre-install`, `pre-upgrade`) that runs Alembic migrations.
- The migration job MUST:
  - Run as a Kubernetes Job (not in the application container's entrypoint)
  - Wait for the database to be ready
  - Use the same image as the application
  - Have a backoff limit (3 retries)
- Migration and application startup MUST be ordered: migration completes before new pods start.

### K8S-04: Health Probes (HIGH)

- The deployment MUST configure:
  - `livenessProbe`: `GET /health/live` (is the process alive?)
  - `readinessProbe`: `GET /health/ready` (can it serve traffic? DB + Redis reachable)
  - `startupProbe`: `GET /health` with a longer timeout (for slow starts with migrations)
- Probes MUST have sensible defaults (period: 10s, timeout: 5s, failure threshold: 3).

### K8S-05: Horizontal Pod Autoscaling (MEDIUM)

- The chart MUST support HPA when `autoscaling.enabled = true`.
- Scale on CPU utilization (default: 80%) and/or custom metrics (requests per second).
- Minimum replicas: 2 (high availability).
- The application MUST be stateless (all state in Postgres/Redis), enabling safe horizontal scaling.

### K8S-06: Network Policies (MEDIUM)

- The chart SHOULD include optional NetworkPolicy resources:
  - Vaultic pods can reach: PostgreSQL, Redis, and egress (for SAML, social login, webhooks)
  - Only ingress controller can reach Vaultic pods on port 8000
  - PostgreSQL and Redis pods are reachable only from Vaultic pods

### K8S-07: Prometheus Metrics (LOW)

- The application SHOULD expose a `/metrics` endpoint (Prometheus format).
- Metrics: request count, request latency (p50/p95/p99), active sessions, login success/failure rate, token issuance rate.
- The chart SHOULD include a ServiceMonitor resource for Prometheus Operator.

### K8S-08: Helm Chart Testing (LOW)

- The chart MUST pass `helm lint`.
- The chart MUST include `helm test` pods that verify the deployment:
  - Connection test to the API (`/health`)
  - Connection test to PostgreSQL
  - Connection test to Redis

---

## Out of Scope

- Kubernetes Operator (CRD-based management of Vaultic) — overkill for Tier 3
- Multi-cluster / federation — Tier 3+
- Service mesh integration (Istio, Linkerd) — works without special config
- ARM64 images — Tier 3+ (need multi-arch Docker builds)

---

## Decisions (resolved)

- [x] **Subcharts:** External Postgres/Redis by default in production values, with optional disabled-by-default subcharts (`postgresql.enabled=false`, `redis.enabled=false`) for quick dev/eval clusters.
- [x] **Chart location:** Keep source in main repo (`deploy/helm/vaultic`) and publish packaged OCI charts (`oci://ghcr.io/vaultic-dev/charts/vaultic`) via GitHub Actions on release tags.
- [x] **Deployment vs StatefulSet:** Deployment only. Vaultic API and workers are stateless (all state lives in Postgres + Redis).
