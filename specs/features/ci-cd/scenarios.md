# Scenarios: CI/CD Pipeline

## CI-01: Pipeline triggers

### Scenario: PR triggers pipeline
**Given** a developer opens a pull request to `main`
**When** the PR is created
**Then** all CI jobs start running
**And** the PR cannot be merged until all required jobs pass

### Scenario: Docs-only change skips pipeline
**Given** a PR that only changes `.md` files in `specs/` and `research/`
**When** the PR is opened
**Then** the lint and test jobs are skipped (or pass immediately)

---

## CI-02: Backend lint

### Scenario: Linting catches style violation
**Given** a PR introduces a Python file with an unused import
**When** `ruff check` runs
**Then** the backend-lint job fails
**And** the PR is blocked from merging

### Scenario: Type error caught by mypy
**Given** a PR introduces a type mismatch (e.g., passing `str` where `UUID` is expected)
**When** `mypy` runs
**Then** the backend-lint job fails

---

## CI-03: Backend tests

### Scenario: Test failure blocks merge
**Given** a PR introduces a change that breaks an existing test
**When** `pytest` runs in CI
**Then** the backend-test job fails
**And** the PR is blocked from merging
**And** the test failure output is visible in the job log

### Scenario: Coverage report generated
**Given** all tests pass
**When** the backend-test job completes
**Then** a coverage XML report is uploaded as a job artifact

---

## CI-04: Frontend lint and build

### Scenario: Build failure caught
**Given** a PR introduces a TypeScript/JSX syntax error
**When** `npm run build` runs
**Then** the frontend-lint-build job fails

---

## CI-05: Docker build verification

### Scenario: Dockerfile builds successfully
**Given** a PR changes the backend code
**When** `docker build` runs for the backend Dockerfile
**Then** the image builds without errors

---

## CI-07: Parallel execution

### Scenario: Jobs run in parallel
**Given** a PR is opened
**When** CI starts
**Then** backend-lint, backend-test, frontend-lint-build, and docker-build start simultaneously
**And** the total pipeline time is bounded by the slowest job, not the sum of all jobs
