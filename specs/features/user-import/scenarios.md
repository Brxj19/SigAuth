# Scenarios: User Import / Export

## IMP-01: CSV Import

### Scenario: Import users from CSV
**Given** an org admin uploads a CSV with 100 users (email, first_name, last_name)
**When** the import is processed
**Then** 100 users are created in the org
**And** the response shows: created = 100, updated = 0, errors = 0

### Scenario: Import updates existing users
**Given** org X has user `alice@acme.com` with `first_name = "Alice"`
**When** a CSV is imported with `alice@acme.com, Alicia, Smith`
**Then** Alice's first_name is updated to "Alicia" and last_name to "Smith"
**And** the response shows: created = 0, updated = 1

### Scenario: Import with invalid emails
**Given** a CSV with 10 rows, 2 of which have invalid emails ("not-an-email", "")
**When** the import is validated
**Then** the 8 valid users are imported
**And** the response shows: created = 8, errors = 2 with row numbers and error messages

### Scenario: Import assigns groups
**Given** a CSV with column `groups = "engineering,devops"`
**And** groups "engineering" and "devops" exist in the org
**When** the import is processed
**Then** each user is added to both groups

---

## IMP-02: Password Import

### Scenario: Import bcrypt-hashed passwords
**Given** a CSV with `password_hash = "bcrypt:$2b$12$..."` for each user
**When** the import is processed
**Then** the bcrypt hash is stored directly in the `password_hash` column
**And** users can log in with their existing passwords

### Scenario: Import without passwords requires first-login set
**Given** a CSV without a `password_hash` column
**When** the import is processed
**Then** users are created with `password_hash = NULL`
**And** on first login, they are redirected to set a password (or use SSO/social)

---

## IMP-03: Bulk Import

### Scenario: Large import processed asynchronously
**Given** an admin submits a JSON import with 5,000 users
**When** the system receives the request
**Then** it returns `202 Accepted` with a `job_id`
**And** `GET /import/{job_id}` shows status = `processing`, progress = "2500/5000"
**And** when complete, status = `completed` with the full summary

---

## IMP-05: CSV Export

### Scenario: Export all users as CSV
**Given** org X has 500 users
**When** the admin calls `GET /users/export?format=csv`
**Then** a CSV file is returned with 500 rows + header
**And** columns include: email, first_name, last_name, is_active, created_at, groups, roles
**And** no password hashes are included

### Scenario: Large export is streamed
**Given** org X has 50,000 users
**When** the admin requests a CSV export
**Then** the response uses chunked transfer encoding
**And** memory usage stays constant (not 50K users buffered)

---

## IMP-07: Audit

### Scenario: Import is audited
**Given** an admin imports 200 users via CSV
**When** the import completes
**Then** an audit event `users.imported` is logged with: actor, org_id, count=200, source="csv"
**And** 200 individual `user.created` audit events are logged
