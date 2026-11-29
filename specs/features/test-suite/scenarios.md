# Scenarios: Test Suite

These are meta-scenarios — they describe what the test infrastructure itself must do, not individual feature tests. Individual feature tests are defined in each feature's own `scenarios.md`.

## Scenario: Test database is isolated
**Given** the test suite is running
**When** a test creates data (users, orgs, tokens)
**Then** the data is not visible to other tests
**And** the data does not persist after the test completes

## Scenario: Test database has current schema
**Given** the test suite starts
**When** the test database is initialized
**Then** all Alembic migrations have been applied
**And** the schema matches what the production database would have

## Scenario: Test suite runs without external dependencies beyond Postgres and Redis
**Given** Docker Compose is running with PostgreSQL and Redis
**When** `pytest` is invoked
**Then** all tests run to completion without needing any other services (no SMTP, no external APIs)

## Scenario: Failed test produces actionable output
**Given** a test fails
**When** the test report is generated
**Then** the failure message includes: the endpoint called, the expected vs actual status code, and the response body

## Scenario: Coverage report generated
**Given** the test suite completes
**When** coverage is measured
**Then** a coverage report is generated showing line-by-line coverage per module
**And** the total backend coverage is ≥80%

## Scenario: Auth flow integration test roundtrip
**Given** a test org, user, and OIDC application exist
**When** the test executes the full OIDC authorize → login → token exchange → userinfo flow
**Then** the userinfo response contains the correct user data
**And** all intermediate tokens are valid
