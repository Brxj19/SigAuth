# Feature: CI/CD Pipeline

**Status:** Draft
**Priority:** P0 (Tier 0 — fix before launch)
**Depends on:** Test suite (TST-01 through TST-06)

## Overview

Vaultic has no CI/CD. No GitHub Actions, no linting in CI, no automated tests, no build verification. Code can be pushed to main with syntax errors, failing tests, or security vulnerabilities. This spec defines the GitHub Actions pipeline that gates every merge.

---

## Requirements

### CI-01: Pipeline Triggers (HIGH)

- The pipeline MUST run on every push to `main` and on every pull request targeting `main`.
- The pipeline MUST run on pushes to any `feature/*` branch.
- The pipeline SHOULD NOT run on pushes to branches that only change documentation (`*.md`, `docs/`, `specs/`, `research/`).
- The pipeline MUST block PR merges if any required job fails.

### CI-02: Backend Lint & Type Check Job (HIGH)

- The job MUST run:
  1. `ruff check backend/` — linting (replaces flake8)
  2. `ruff format --check backend/` — formatting verification
  3. `mypy backend/app/ --ignore-missing-imports` — type checking
- The job MUST use Python 3.12 (matching the Dockerfile).
- The job MUST cache pip dependencies for speed.
- The job MUST fail if any check fails.

### CI-03: Backend Test Job (HIGH)

- The job MUST:
  1. Start PostgreSQL 16 and Redis 7 as service containers
  2. Install Python dependencies
  3. Run Alembic migrations against the test database
  4. Run `pytest backend/tests/ --cov=app --cov-report=xml`
  5. Upload the coverage report as an artifact
- The job MUST fail if any test fails.
- The job MUST fail if coverage drops below 80% (once the test suite reaches that threshold).
- PostgreSQL and Redis service containers MUST use the same versions as the Docker Compose stack.

### CI-04: Frontend Lint & Build Job (HIGH)

- The job MUST run:
  1. `npm ci` — install dependencies from lockfile
  2. `npm run lint` — ESLint (requires adding a lint script to package.json)
  3. `npm run build` — Vite production build (verifies no build errors)
- The job MUST use Node 20 (matching the Dockerfile).
- The job MUST cache `node_modules` for speed.
- The job MUST fail if any check fails.

### CI-05: Docker Build Verification (MEDIUM)

- The job MUST build the backend and frontend Docker images to verify Dockerfiles are valid.
- The job MUST NOT push images to any registry (that's a deployment concern).
- The job SHOULD use Docker layer caching for speed.
- The job MAY run `docker compose up -d` and verify `/health/ready` returns 200.

### CI-06: Security Scanning (MEDIUM)

- The pipeline SHOULD run `pip-audit` to check Python dependencies for known vulnerabilities.
- The pipeline SHOULD run `npm audit --audit-level=high` to check JS dependencies.
- These jobs SHOULD NOT block merges (advisory only) until the dependency tree is clean.
- Once clean, they MUST block merges for HIGH/CRITICAL vulnerabilities.

### CI-07: Pipeline Structure (HIGH)

```
┌──────────────────────────────────────────────────────────────┐
│                     PR / Push to main                        │
├──────────────┬───────────────┬───────────────┬───────────────┤
│  backend-    │  backend-     │  frontend-    │  docker-      │
│  lint        │  test         │  lint-build   │  build        │
│              │               │               │               │
│  ruff check  │  postgres 16  │  npm ci       │  docker build │
│  ruff format │  redis 7      │  npm lint     │  (backend)    │
│  mypy        │  alembic      │  npm build    │  docker build │
│              │  pytest+cov   │               │  (frontend)   │
├──────────────┴───────────────┴───────────────┴───────────────┤
│                     All must pass                            │
├──────────────────────────────────────────────────────────────┤
│  security-scan (advisory)                                    │
│  pip-audit + npm audit                                       │
└──────────────────────────────────────────────────────────────┘
```

- `backend-lint`, `backend-test`, `frontend-lint-build`, and `docker-build` MUST run in parallel.
- All four MUST pass for the PR to be mergeable.
- `security-scan` runs in parallel but is advisory (does not block merge initially).

### CI-08: Branch Protection (HIGH)

- The `main` branch MUST have branch protection enabled:
  - Require status checks to pass before merging
  - Required checks: `backend-lint`, `backend-test`, `frontend-lint-build`
  - Require branches to be up to date before merging
  - Require pull request reviews: at least 1 (can be relaxed for solo founder)
- Direct pushes to `main` SHOULD be disallowed once the pipeline is in place.

### CI-09: Workflow File (HIGH)

- The workflow MUST be defined in `.github/workflows/ci.yml`.
- The workflow MUST use specific action versions (pinned by SHA, not `@v4`).
- The workflow MUST set `concurrency` to cancel in-flight runs when a new push arrives to the same PR.

---

## Out of Scope

- Continuous Deployment (auto-deploy on merge) — Tier 2+
- Docker image publishing to a registry — Tier 2+
- Release automation (changelog, tagging) — Tier 1+
- E2E tests in CI — deferred until e2e tests are stable
- Performance/load testing in CI — Tier 3
- Multi-platform Docker builds (ARM64) — Tier 2+
- Kubernetes/Helm deployment — Tier 3

---

## Decisions (resolved)

- [x] **Test infrastructure in CI:** GitHub Actions service containers (`postgres:16`, `redis:7`) — faster, native caching, zero DinD overhead.
- [x] **Pre-commit hooks:** Yes (opt-in, not blocking CI) with `ruff`, `ruff-format`, and `eslint`/`prettier` via `.pre-commit-config.yaml`.
- [x] **Coverage threshold:** Start at 60% immediately, ratchet up per milestone (60% → 70% → 80%) so CI prevents regressions without blocking early refactors.
