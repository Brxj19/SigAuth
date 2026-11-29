# Architecture: Data Model

**Status:** Draft
**Priority:** P0 (Tier 0 — fix before new features)
**Last updated:** 2026-11-29

---

## 1. Current State — What Exists

### Entity Relationship (current)

```
organizations ─────────────────────────────────────────────────────┐
  │ 1:N                                                            │
  ├── users ──────────── group_members ──── groups                 │
  │     │                                    │  │                  │
  │     │                              group_roles ── roles        │
  │     │                                    │                     │
  │     │                    application_group_assignments          │
  │     │                              │                           │
  │     ├── tokens                applications                     │
  │     ├── password_reset_tokens     │                            │
  │     ├── notifications        application_role_mappings         │
  │     └── notification_preferences                               │
  │                                                                │
  ├── audit_log                                                    │
  ├── email_deliveries                                             │
  └── authorization_codes                                          │
```

### Tables (15 total)

| Table | PK | Rows scale | Purpose |
|---|---|---|---|
| `organizations` | UUID | Low (100s) | Tenant isolation root |
| `users` | UUID | High (100K+) | User identity |
| `applications` | UUID | Low (10s per org) | OAuth clients |
| `roles` | UUID | Low (10s per org) | Permission bundles |
| `groups` | UUID | Low-Med (100s per org) | User grouping |
| `group_members` | (group_id, user_id) | Med-High | User ↔ Group join |
| `group_roles` | (group_id, role_id) | Low | Group ↔ Role join |
| `application_group_assignments` | (app_id, group_id) | Low | App ↔ Group access |
| `application_role_mappings` | UUID | Low | Source → app role mapping |
| `tokens` | UUID | Very High (millions) | Issued JWT metadata |
| `authorization_codes` | code (text) | Med (short-lived) | OIDC auth codes |
| `password_reset_tokens` | token (text) | Low | Reset/onboarding tokens |
| `audit_log` | BigInt | Very High (append-only) | Security audit trail |
| `email_deliveries` | UUID | Med | Email queue & tracking |
| `notifications` | UUID | Med-High | In-app notifications |
| `notification_preferences` | UUID | Low-Med | Per-user event prefs |

---

## 2. Problems with the Current Model

### CRITICAL

#### 2.1 Billing/subscription data stored as JSON blob
Organization `settings` column (JSON) holds billing state: plan, subscription period, payment history, checkout sessions. This means:
- No transactional guarantees on payment state transitions
- Cannot query across orgs (e.g., "all orgs with expired subscriptions")
- Concurrent mutations can corrupt the JSON
- No foreign key integrity on billing records

**Fix:** Create proper `plans`, `subscriptions`, `payments` tables.

#### 2.2 Org settings is a catch-all JSON column
The `settings` column on `organizations` holds: `allow_social_login`, `enforce_mfa`, `session_lifetime_seconds`, `require_email_verification`, plus all billing data. Mixing configuration, feature flags, and billing in one untyped JSON column makes it:
- Impossible to validate at the DB level
- Hard to query ("all orgs with MFA enforced")
- Easy to corrupt with a bad update

**Fix:** Promote key settings to real columns. Create an `org_security_policies` table for configurable security settings.

#### 2.3 No `refresh_token_family_id` on tokens table
Refresh token rotation with reuse detection requires tracking token families. Currently this is done in Redis only. If Redis is flushed, the rotation chain is lost.

**Fix:** Add `family_id` column to `tokens` table for refresh tokens.

### HIGH

#### 2.4 Missing indexes
- `users` has no index on `(org_id, email)` — the most common lookup
- `users` has no index on `(org_id, status)` — needed for user listing
- `tokens` has no index on `(user_id, token_type, revoked)` — needed for active token queries
- `tokens` has no index on `expires_at` — needed for cleanup jobs
- `authorization_codes` has no index on `expires_at` — needed for cleanup
- `notifications` has no index on `(user_id, read)` — the primary query pattern

#### 2.5 No `ondelete` CASCADE consistency
- `users.org_id` has no `ondelete` — deleting an org leaves orphan users
- `tokens.user_id` has no `ondelete` — deleting a user leaves orphan tokens
- `tokens.org_id` has no `ondelete` — same
- `authorization_codes` FK columns have no `ondelete`
- `password_reset_tokens.user_id` has no `ondelete`

Some join tables correctly use `CASCADE` (`group_members`, `group_roles`), but the pattern is inconsistent.

#### 2.6 MFA secret stored on user row
`users.mfa_secret` and `users.mfa_recovery_codes` are columns on the user table. When we add more MFA methods (WebAuthn, SMS), this won't scale. Each MFA method should be a separate row in a `user_mfa_methods` table.

#### 2.7 `password_hash` is NOT NULL but shouldn't be for all future auth methods
When social login or passkeys are primary auth, there's no password. Currently `password_hash` is `nullable=False`, which means every user MUST have a password. This blocks passwordless flows.

### MEDIUM

#### 2.8 No `updated_at` on several tables
- `roles` — no `updated_at`
- `authorization_codes` — no `updated_at`  
- `password_reset_tokens` — no `updated_at`
- `audit_log` — no `updated_at` (acceptable for append-only)

#### 2.9 Text columns used where enums would be safer
`users.status`, `organizations.status`, `applications.app_type`, `tokens.token_type` are all `Text`. PostgreSQL `ENUM` or `CHECK` constraints would prevent invalid values at the DB level.

#### 2.10 `lazy="selectin"` on all relationships
Every relationship uses `selectin` loading, which means loading an org loads ALL its users, apps, roles, and groups. At scale this is a memory bomb. Most should be `lazy="raise"` (force explicit loading) or `lazy="noload"`.

---

## 3. Target Data Model

### New tables to add

#### `subscriptions`
```
subscriptions
├── id              UUID PK
├── org_id          UUID FK → organizations (UNIQUE — one active sub per org)
├── plan_id         UUID FK → plans
├── status          TEXT CHECK (active, trialing, past_due, canceled, expired)
├── current_period_start  TIMESTAMPTZ
├── current_period_end    TIMESTAMPTZ
├── cancel_at_period_end  BOOLEAN DEFAULT false
├── payment_provider      TEXT (razorpay, stripe, demo)
├── provider_subscription_id  TEXT
├── created_at      TIMESTAMPTZ
├── updated_at      TIMESTAMPTZ
```

#### `plans`
```
plans
├── id              UUID PK
├── name            TEXT UNIQUE (free, starter, professional, enterprise)
├── display_name    TEXT
├── max_users       INT (NULL = unlimited)
├── max_applications INT (NULL = unlimited)
├── features        TEXT[] (sso, scim, custom_domain, audit_export, ...)
├── price_monthly_cents  INT
├── price_annual_cents   INT
├── currency        TEXT DEFAULT 'USD'
├── is_public       BOOLEAN DEFAULT true
├── created_at      TIMESTAMPTZ
```

#### `payments`
```
payments
├── id              UUID PK
├── org_id          UUID FK → organizations
├── subscription_id UUID FK → subscriptions
├── amount_cents    INT
├── currency        TEXT
├── status          TEXT CHECK (pending, succeeded, failed, refunded)
├── payment_provider TEXT
├── provider_payment_id TEXT
├── created_at      TIMESTAMPTZ
```

#### `user_mfa_methods`
```
user_mfa_methods
├── id              UUID PK
├── user_id         UUID FK → users (CASCADE)
├── method_type     TEXT CHECK (totp, webauthn, sms, recovery_codes)
├── secret          TEXT (encrypted — TOTP secret, WebAuthn credential, phone number)
├── metadata        JSONB (device name, public key, transports, etc.)
├── is_default      BOOLEAN DEFAULT false
├── verified        BOOLEAN DEFAULT false
├── created_at      TIMESTAMPTZ
├── last_used_at    TIMESTAMPTZ
```

#### `identity_providers` (for social login + SAML inbound)
```
identity_providers
├── id              UUID PK
├── org_id          UUID FK → organizations (CASCADE)
├── type            TEXT CHECK (google, github, microsoft, saml, oidc)
├── name            TEXT
├── client_id       TEXT
├── client_secret   TEXT (encrypted)
├── config          JSONB (issuer_url, metadata_url, attribute_mapping, etc.)
├── enabled         BOOLEAN DEFAULT true
├── created_at      TIMESTAMPTZ
├── updated_at      TIMESTAMPTZ
```

#### `user_identities` (linking users to external IdPs)
```
user_identities
├── id              UUID PK
├── user_id         UUID FK → users (CASCADE)
├── provider_id     UUID FK → identity_providers (CASCADE)
├── external_id     TEXT NOT NULL
├── email           TEXT
├── profile_data    JSONB
├── created_at      TIMESTAMPTZ
├── last_login_at   TIMESTAMPTZ
├── UNIQUE (provider_id, external_id)
```

#### `webhooks`
```
webhooks
├── id              UUID PK
├── org_id          UUID FK → organizations (CASCADE)
├── url             TEXT NOT NULL
├── events          TEXT[] (user.created, user.login, user.deleted, ...)
├── secret          TEXT NOT NULL (HMAC signing key)
├── enabled         BOOLEAN DEFAULT true
├── created_at      TIMESTAMPTZ
├── updated_at      TIMESTAMPTZ
```

#### `webhook_deliveries`
```
webhook_deliveries
├── id              UUID PK
├── webhook_id      UUID FK → webhooks (CASCADE)
├── event_type      TEXT
├── payload         JSONB
├── status          TEXT CHECK (pending, delivered, failed, dead)
├── http_status     INT
├── attempt_count   INT DEFAULT 0
├── next_retry_at   TIMESTAMPTZ
├── delivered_at    TIMESTAMPTZ
├── created_at      TIMESTAMPTZ
```

#### `org_security_policies`
```
org_security_policies
├── org_id                      UUID PK FK → organizations
├── enforce_mfa                 BOOLEAN DEFAULT false
├── allowed_mfa_methods         TEXT[] DEFAULT '{totp}'
├── password_min_length         INT DEFAULT 8
├── password_require_uppercase  BOOLEAN DEFAULT true
├── password_require_number     BOOLEAN DEFAULT true
├── password_require_special    BOOLEAN DEFAULT true
├── password_max_age_days       INT DEFAULT 90
├── password_history_count      INT DEFAULT 0
├── session_lifetime_seconds    INT DEFAULT 3600
├── max_failed_login_attempts   INT DEFAULT 5
├── lockout_duration_seconds    INT DEFAULT 900
├── ip_allowlist                TEXT[]
├── require_email_verification  BOOLEAN DEFAULT true
├── updated_at                  TIMESTAMPTZ
```

### Modifications to existing tables

#### `users` — changes
```diff
- password_hash          TEXT NOT NULL
+ password_hash          TEXT NULL          ← allow passwordless users

- mfa_enabled            BOOLEAN
- mfa_secret             TEXT
- mfa_recovery_codes     TEXT
- mfa_recovery_codes_generated_at TIMESTAMPTZ
+ mfa_enabled            BOOLEAN           ← keep as denormalized flag
  (MFA details move to user_mfa_methods table)
```

#### `tokens` — add columns
```diff
+ family_id              UUID NULL         ← refresh token rotation family
+ INDEX idx_tokens_family (family_id)
+ INDEX idx_tokens_user_type (user_id, token_type, revoked)
+ INDEX idx_tokens_expires (expires_at)
```

#### `organizations` — clean up settings
```diff
- settings               JSON              ← remove catch-all blob
+ allow_social_login     BOOLEAN DEFAULT false
+ logo_url               TEXT NULL
+ primary_color          TEXT NULL
+ metadata               JSONB DEFAULT '{}' ← only for truly dynamic data
  (billing → subscriptions table)
  (security → org_security_policies table)
```

---

## 4. Target ER Diagram

```
                        ┌──────────────────┐
                        │  plans           │
                        └────────┬─────────┘
                                 │ 1:N
┌─────────────┐         ┌───────▼──────────┐         ┌─────────────────────┐
│ identity_   │         │  subscriptions   │         │ org_security_       │
│ providers   │◄────────┤                  ├────────►│ policies            │
└──────┬──────┘    N:1  │  organizations   │  1:1    └─────────────────────┘
       │                └────────┬─────────┘
       │                    1:N  │  1:N  1:N
       │           ┌────────────┼────────────┐
       │           │            │            │
       │    ┌──────▼───┐  ┌────▼────┐  ┌────▼────┐
       │    │  users    │  │  apps   │  │  roles  │
       │    └──┬───┬────┘  └────┬───┘  └────┬────┘
       │       │   │            │           │
       │       │   │    ┌───────┴────┐      │
  ┌────▼────┐  │   │    │ app_group_ │      │
  │ user_   │  │   │    │ assignments│      │
  │identitie│◄─┘   │    └────┬───────┘  ┌───▼────┐
  └─────────┘      │         │          │ group_ │
                   │    ┌────▼────┐     │ roles  │
  ┌─────────────┐  │    │ groups  │◄────┘        │
  │ user_mfa_   │  │    └────┬────┘    ┌─────────┘
  │ methods     │◄─┘         │         │
  └─────────────┘      ┌────▼─────┐    │
                       │ group_   │    │
  ┌──────────┐         │ members  │    │
  │ tokens   │◄─── users          │    │
  └──────────┘         └──────────┘    │
                                       │
  ┌──────────────┐    ┌──────────────┐ │
  │ webhooks     │    │ app_role_    │◄┘
  └──────┬───────┘    │ mappings     │
         │            └──────────────┘
  ┌──────▼───────┐
  │ webhook_     │    ┌──────────────┐
  │ deliveries   │    │ audit_log    │
  └──────────────┘    └──────────────┘

  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐
  │ email_       │    │ auth_codes   │    │ password_    │
  │ deliveries   │    │              │    │ reset_tokens │
  └──────────────┘    └──────────────┘    └──────────────┘

  ┌──────────────┐    ┌──────────────────────┐
  │ notifications│    │ notification_prefs   │
  └──────────────┘    └──────────────────────┘

  ┌──────────┐
  │ payments │
  └──────────┘
```

---

## 5. Migration Strategy

The data model rework MUST be done as incremental Alembic migrations, not a big-bang rewrite.

### Order of operations
1. **Add new tables** (`plans`, `subscriptions`, `payments`, `user_mfa_methods`, `identity_providers`, `user_identities`, `webhooks`, `webhook_deliveries`, `org_security_policies`) — no breaking changes
2. **Add missing indexes** on existing tables — no breaking changes
3. **Add missing `ondelete` cascades** — requires checking no orphans exist first
4. **Add `family_id` to tokens** — no breaking changes
5. **Make `password_hash` nullable** — no breaking changes (existing rows all have values)
6. **Migrate billing data** from `org.settings` JSON → `subscriptions`/`payments` tables
7. **Migrate MFA data** from `users` columns → `user_mfa_methods` table
8. **Migrate org settings** from `settings` JSON → real columns + `org_security_policies`
9. **Drop old columns/data** after migration is verified
10. **Add CHECK constraints** on status/type columns

Each step is a separate Alembic migration with its own test.

---

## 6. Data Immutability

Not all rows are equal. Some data MUST be append-only for audit, compliance, and correctness. Others are freely mutable. Getting this wrong means lost audit trails or unnecessary complexity.

### Immutable tables (append-only, never UPDATE or DELETE)

| Table | Why immutable | Write pattern |
|---|---|---|
| `audit_log` | Legal/compliance evidence. If audit rows can be edited, the audit trail is worthless. | INSERT only. No UPDATE, no DELETE, no soft-delete. |
| `payments` | Financial records. A payment happened or it didn't. Corrections are new rows (refunds, adjustments), not edits to old ones. | INSERT only. Status changes (pending → succeeded) are the ONE exception — only during processing, never after `succeeded` or `refunded`. |
| `webhook_deliveries` | Delivery attempts are facts. Retries are new attempts, not edits. | INSERT only. `attempt_count`, `http_status`, and `next_retry_at` update during active delivery, then freeze once terminal (`delivered` or `dead`). |
| `email_deliveries` | Same as webhook deliveries — delivery is a fact. | INSERT only. Status updates during active delivery, then frozen. |

### Soft-immutable tables (append-heavy, rare updates, never hard delete)

| Table | Mutation rules |
|---|---|
| `tokens` | INSERT on issue. Only `revoked` flag can be set to `true` (one-way flip). Never UPDATE other columns. Never DELETE — expired tokens are evidence of issued sessions. |
| `authorization_codes` | INSERT on issue. Only `used_at` can be set once (one-way). Never reuse a code row. |
| `password_reset_tokens` | INSERT on issue. Only `used` flag flips once. |
| `user_identities` | INSERT on first social/SAML login. `last_login_at` and `profile_data` update on each login. Never DELETE — unlinking is a soft-delete or new audit event. |
| `subscriptions` | Status transitions follow a state machine: `trialing → active → past_due → canceled/expired`. No backward transitions. Reactivation is a new subscription row. |

### Mutable tables (normal CRUD)

| Table | Notes |
|---|---|
| `organizations` | Settings change, branding changes. Soft-delete via `deleted_at`. |
| `users` | Profile updates, password changes, status transitions. Soft-delete via `deleted_at`. |
| `applications` | Config changes (redirect URIs, scopes, token lifetimes). Soft-delete. |
| `roles`, `groups` | CRUD by admins. Hard delete is acceptable (cascade removes memberships). |
| `group_members`, `group_roles` | Join tables — INSERT/DELETE freely. |
| `plans` | Admin-managed. Rows are versioned (never delete a plan with active subscriptions — set `is_public = false`). |
| `org_security_policies` | Mutable config. One row per org, upsert pattern. |
| `webhooks` | CRUD by admins. Soft-delete (keep delivery history intact). |
| `identity_providers` | Config changes. Soft-delete (keep user_identities intact). |
| `notifications`, `notification_preferences` | Freely mutable. Notifications can be hard-deleted after read + age. |

### Enforcement strategy

Immutability MUST be enforced at multiple layers:
1. **Application layer** — SQLAlchemy model methods that raise on illegal mutations
2. **Database layer** — PostgreSQL trigger that prevents UPDATE/DELETE on `audit_log`:
   ```sql
   CREATE OR REPLACE FUNCTION prevent_audit_mutation() RETURNS trigger AS $$
   BEGIN
     RAISE EXCEPTION 'audit_log rows are immutable';
   END;
   $$ LANGUAGE plpgsql;

   CREATE TRIGGER audit_log_immutable
     BEFORE UPDATE OR DELETE ON audit_log
     FOR EACH ROW EXECUTE FUNCTION prevent_audit_mutation();
   ```
3. **Subscription state machine** — CHECK constraint or trigger ensuring valid transitions only

---

## 7. Data Growth & Retention

### Growth projections

Assuming a mid-stage deployment: 500 orgs, 50K users, 200 apps.

| Table | Growth rate | Rows at 1 year | Rows at 3 years | Dominant factor |
|---|---|---|---|---|
| `tokens` | ~10K/day | ~3.6M | ~11M | Every login issues access + refresh + id tokens |
| `audit_log` | ~5K/day | ~1.8M | ~5.5M | Every auth event, admin action, config change |
| `webhook_deliveries` | ~2K/day | ~730K | ~2.2M | Proportional to webhooks configured × events |
| `email_deliveries` | ~500/day | ~180K | ~550K | Verification, password reset, notifications |
| `authorization_codes` | ~3K/day (short-lived) | ~50K live | ~50K live | Expire in 10 minutes, purgeable |
| `users` | Varies | ~50K | ~200K | Dependent on customer growth |
| `notifications` | ~1K/day | ~365K | ~1.1M | Admin actions, security alerts |
| Everything else | Low | <10K | <50K | Config/admin-managed |

### Partitioning strategy

Tables that grow past ~10M rows MUST be partitioned. PostgreSQL native declarative partitioning.

#### `audit_log` — partition by RANGE on `created_at` (monthly)
```sql
CREATE TABLE audit_log (
    id BIGINT GENERATED ALWAYS AS IDENTITY,
    org_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    ...
) PARTITION BY RANGE (created_at);

CREATE TABLE audit_log_2027_01 PARTITION OF audit_log
    FOR VALUES FROM ('2027-01-01') TO ('2027-02-01');
```
- New partition created automatically by a monthly cron job or pg_partman
- Queries with `WHERE created_at BETWEEN ...` only scan relevant partitions
- Old partitions can be detached and archived without touching live data

#### `tokens` — partition by RANGE on `created_at` (monthly)
- Same pattern as audit_log
- Expired/revoked tokens in old partitions can be detached for archival
- Active token lookups use the `jti` index (hits current partition)

#### `webhook_deliveries` — partition by RANGE on `created_at` (quarterly)
- Lower volume than tokens/audit, quarterly partitions are sufficient

#### Tables that DON'T need partitioning
Everything else stays as regular tables. At <1M rows they perform fine with proper indexes.

### Retention policies

Not all data needs to live in hot storage forever. Retention tiers:

| Table | Hot (live DB) | Warm (archived partitions) | Cold (object storage) | Delete |
|---|---|---|---|---|
| `audit_log` | 90 days | 2 years | 7 years | After 7 years (configurable per org) |
| `tokens` | 30 days past expiry | 1 year | Not needed | After 1 year |
| `authorization_codes` | 1 hour past expiry | — | — | Purge immediately |
| `password_reset_tokens` | 7 days past expiry | — | — | Purge immediately |
| `webhook_deliveries` | 30 days | 1 year | — | After 1 year |
| `email_deliveries` | 30 days | 6 months | — | After 6 months |
| `notifications` | 90 days (read) | — | — | After 90 days if read |
| `payments` | Forever (hot) | — | — | Never (financial records) |

### Purge jobs

Background jobs MUST run on a schedule to enforce retention:

1. **Token purge** — daily, deletes tokens where `expires_at < now() - interval '30 days'` AND `revoked = true`
2. **Auth code purge** — hourly, deletes codes where `expires_at < now() - interval '1 hour'`
3. **Reset token purge** — daily, deletes tokens where `expires_at < now() - interval '7 days'`
4. **Notification cleanup** — weekly, deletes notifications where `read = true` AND `created_at < now() - interval '90 days'`
5. **Partition management** — monthly, creates next month's partitions, detaches partitions past the hot window

Purge jobs MUST:
- Run in batches (1000 rows per DELETE to avoid long locks)
- Log how many rows were purged (to audit_log, ironically)
- Be idempotent (safe to re-run)
- Never touch immutable tables that haven't passed their retention period

### Soft delete vs hard delete

| Pattern | Used for | Mechanism |
|---|---|---|
| **Soft delete** | `organizations`, `users`, `applications`, `webhooks`, `identity_providers` | `deleted_at TIMESTAMPTZ NULL` column. Queries filter `WHERE deleted_at IS NULL`. |
| **Hard delete** | `groups`, `roles`, `group_members`, `group_roles`, `app_group_assignments`, `app_role_mappings` | CASCADE from parent. No recovery needed — these are configuration, not identity. |
| **Purge (timed hard delete)** | `tokens`, `authorization_codes`, `password_reset_tokens`, `notifications`, `email_deliveries`, `webhook_deliveries` | Background jobs delete rows past retention. Not user-triggered. |
| **Never delete** | `audit_log`, `payments` | Immutable records. Retention is archival (detach partition), not deletion. |

---

## 8. Access Control & Permission Model

This is the most critical section of the data model. For an IAM product, the permission model IS the product. The current implementation has fundamental design flaws that must be fixed before any new features.

### Current state — what's broken

The current permission resolution chain:

```
User → GroupMember → Group → GroupRole → Role → permissions (TEXT[])
                                                     ↑
                                            flat strings: "org:read", "user:create"
```

`resolve_rbac()` unions all permission strings from all roles from all groups. `require_permission()` does exact string matching (`if perm not in permissions`). Super admin gets `["*"]`.

#### Problem 1: No permission registry (CRITICAL)
Permissions are freeform strings. No table, no enum, no CHECK. The seed script hardcodes them. A custom role with `"user:cerate"` (typo) is silently accepted. There is no single source of truth for "what permissions exist in Vaultic."

#### Problem 2: No hierarchy or wildcard matching (CRITICAL)
The `org:admin` role manually lists 17 permissions. If we add `webhook:create` tomorrow, every admin role in every org needs manual updating. There's no concept of `org:*` matching all `org:` permissions, or `*` meaning everything.

#### Problem 3: No deny rules (HIGH)
Only allow lists. Cannot express "this role has everything EXCEPT user:delete." For compliance, some orgs need to explicitly deny dangerous operations regardless of which roles grant them.

#### Problem 4: No role inheritance (HIGH)
Can't define `senior_admin` as "admin + billing:manage". Every role duplicates its full permission list. This means:
- Fixing a permission gap in `admin` doesn't automatically fix it in `senior_admin`
- Role management is error-prone and doesn't scale

#### Problem 5: Stringly-typed application role mapping (HIGH)
`ApplicationRoleMapping.source_value` is a `TEXT` column holding a group/role **name**, not a UUID FK. If a group is renamed, the mapping breaks silently. If a group is deleted, the mapping becomes a dangling reference with no cascade.

#### Problem 6: No app-scoped permission narrowing (HIGH)
When a token is issued for an app, it carries ALL user permissions, not the intersection of (user permissions ∩ app-allowed permissions). This violates the principle of least privilege. An OIDC token for a blog app shouldn't carry `user:delete` just because the user is an org admin.

#### Problem 7: No effective permission caching (MEDIUM)
`resolve_rbac()` runs 2 SQL queries (with `unnest` and `DISTINCT`) on every single protected endpoint call. No caching. At scale with 50+ roles and 100+ permissions this will be a bottleneck.

#### Problem 8: No resource-level permissions (LOW — Tier 2+)
`user:read` means ALL users. Can't scope to "users in group X" or "users I invited." This is acceptable for Tier 0-1 (most IdPs don't do resource-level either) but needs a design for Tier 2.

---

### Target permission model

#### Design principles

1. **Hierarchical permissions with dot notation** — `org.users.create` nests under `org.users.*` which nests under `org.*`
2. **Allow + Deny** — explicit deny always wins over allow
3. **Role inheritance** — a role can extend another role
4. **App-scoped narrowing** — tokens carry the intersection of user permissions and app-allowed permissions
5. **Registry-backed** — every valid permission is a row in a table, typos are caught at assignment time
6. **Cached resolution** — effective permissions computed once, cached in Redis, invalidated on role/group changes

#### New tables

##### `permissions` (the registry)
```
permissions
├── id              UUID PK
├── key             TEXT UNIQUE NOT NULL     ← "org.users.create"
├── display_name    TEXT                     ← "Create Users"
├── description     TEXT
├── category        TEXT NOT NULL            ← "org", "users", "apps", "groups", "roles", "audit", "billing", "webhooks"
├── is_system       BOOLEAN DEFAULT true     ← system perms can't be deleted
├── created_at      TIMESTAMPTZ
```

The registry is seeded with all system permissions and allows orgs to define custom ones (Tier 2).

Permission key format: `{resource}.{action}` or `{resource}.{sub-resource}.{action}`

```
org.read                    ← read org settings
org.update                  ← update org settings
org.users.create            ← create a user
org.users.read              ← list/view users
org.users.update            ← update user profile
org.users.delete            ← soft-delete a user
org.users.reset_password    ← trigger password reset
org.apps.create
org.apps.read
org.apps.update
org.apps.delete
org.groups.create
org.groups.read
org.groups.update
org.groups.delete
org.groups.members.add
org.groups.members.remove
org.roles.create
org.roles.read
org.roles.update
org.audit.read
org.audit.export
org.webhooks.create
org.webhooks.read
org.webhooks.update
org.webhooks.delete
org.billing.read
org.billing.manage
org.settings.security       ← manage org security policies
auth.login                   ← authenticate (every user gets this)
```

##### `role_permissions` (replaces TEXT[] on roles)
```
role_permissions
├── role_id         UUID FK → roles (CASCADE)
├── permission_id   UUID FK → permissions (CASCADE)
├── effect          TEXT CHECK (allow, deny) DEFAULT 'allow'
├── PRIMARY KEY (role_id, permission_id)
```

This replaces the `permissions TEXT[]` column on `roles`. Each row is a typed, FK-backed, allow-or-deny grant.

##### `role_inheritance`
```
role_inheritance
├── role_id         UUID FK → roles (CASCADE)      ← the child role
├── parent_role_id  UUID FK → roles (CASCADE)      ← the role it inherits from
├── PRIMARY KEY (role_id, parent_role_id)
├── CHECK (role_id != parent_role_id)
```

Inheritance rules:
- A role inherits all permissions from its parent(s)
- Multiple inheritance is allowed (a role can extend several roles)
- Circular inheritance MUST be prevented (application-layer check on insert)
- Deny on a child overrides allow on a parent
- Max depth: 5 levels (application-layer check — prevents performance issues)

##### `app_allowed_permissions` (what an app CAN carry in tokens)
```
app_allowed_permissions
├── application_id  UUID FK → applications (CASCADE)
├── permission_id   UUID FK → permissions (CASCADE)
├── PRIMARY KEY (application_id, permission_id)
```

When issuing a token for app X, the effective permissions are:
```
token_permissions = user_effective_permissions ∩ app_allowed_permissions
```

If this table is empty for an app, the app gets NO permissions in its tokens (secure default).

#### Modified tables

##### `roles` — changes
```diff
- permissions       ARRAY(Text)             ← REMOVE
+ (permissions now in role_permissions join table)
+ parent_role_id is now in role_inheritance table
  is_system         BOOLEAN                 ← keep (prevents delete/edit of system roles)
```

##### `application_role_mappings` — fix stringly-typed FKs
```diff
- source_type       TEXT                    ← "group" | "role" (string)
- source_value      TEXT                    ← group/role NAME (string!)
+ source_group_id   UUID FK → groups (CASCADE) NULL
+ source_role_id    UUID FK → roles (CASCADE) NULL
+ CHECK (
+   (source_group_id IS NOT NULL AND source_role_id IS NULL) OR
+   (source_group_id IS NULL AND source_role_id IS NOT NULL)
+ )
  app_role           TEXT                   ← keep for now (what the client app calls this role)
```

---

### Permission resolution algorithm

The effective permissions for a user in a given org, for a given app:

```
1. Find all groups the user belongs to
   SELECT group_id FROM group_members WHERE user_id = :uid

2. Find all roles from those groups (direct roles)
   SELECT role_id FROM group_roles WHERE group_id IN (:group_ids)

3. Expand role inheritance (recursive CTE, max depth 5)
   WITH RECURSIVE role_tree AS (
     SELECT role_id, 0 as depth FROM group_roles WHERE group_id IN (:gids)
     UNION ALL
     SELECT ri.parent_role_id, rt.depth + 1
     FROM role_inheritance ri
     JOIN role_tree rt ON ri.role_id = rt.role_id
     WHERE rt.depth < 5
   )
   SELECT DISTINCT role_id FROM role_tree

4. Collect all permission grants from those roles
   SELECT p.key, rp.effect
   FROM role_permissions rp
   JOIN permissions p ON p.id = rp.permission_id
   WHERE rp.role_id IN (:all_role_ids)

5. Apply allow/deny resolution
   - Start with empty set
   - Add all 'allow' permissions
   - Remove all 'deny' permissions (deny always wins)

6. Apply wildcard expansion
   - "org.*" matches everything starting with "org."
   - "*" matches everything

7. Narrow to app scope (for token issuance only)
   effective = user_permissions ∩ app_allowed_permissions
```

This can be a single SQL query with CTEs:

```sql
WITH user_groups AS (
    SELECT group_id FROM group_members WHERE user_id = :user_id
),
user_roles AS (
    SELECT role_id FROM group_roles
    WHERE group_id IN (SELECT group_id FROM user_groups)
),
role_tree AS (
    SELECT role_id, 0 AS depth FROM user_roles
    UNION ALL
    SELECT ri.parent_role_id, rt.depth + 1
    FROM role_inheritance ri
    JOIN role_tree rt ON ri.role_id = rt.role_id
    WHERE rt.depth < 5
),
all_roles AS (
    SELECT DISTINCT role_id FROM role_tree
),
grants AS (
    SELECT p.key, rp.effect
    FROM role_permissions rp
    JOIN permissions p ON p.id = rp.permission_id
    WHERE rp.role_id IN (SELECT role_id FROM all_roles)
)
SELECT key FROM grants WHERE effect = 'allow'
EXCEPT
SELECT key FROM grants WHERE effect = 'deny';
```

### Wildcard matching

Wildcards are resolved at check time, not storage time:

```python
def has_permission(effective_perms: set[str], required: str) -> bool:
    """Check if effective permissions satisfy the required permission."""
    if required in effective_perms:
        return True
    if "*" in effective_perms:
        return True
    # Check hierarchical wildcards: org.users.create → org.users.* → org.*
    parts = required.split(".")
    for i in range(len(parts) - 1, 0, -1):
        wildcard = ".".join(parts[:i]) + ".*"
        if wildcard in effective_perms:
            return True
    return False
```

### Caching strategy

Effective permissions MUST be cached to avoid the recursive CTE on every request.

```
Redis key:    vaultic:perms:{org_id}:{user_id}
Value:        JSON set of effective permission keys
TTL:          300 seconds (5 minutes)
Invalidation: on ANY change to:
              - group_members (user added/removed from group)
              - group_roles (role assigned/removed from group)
              - role_permissions (permission added/removed from role)
              - role_inheritance (inheritance chain changed)
              - roles (role deleted)
```

Invalidation is coarse-grained by org: any RBAC change in an org invalidates ALL user caches in that org. This is simpler and safer than tracking per-user invalidation. At 50K users per org with 5-minute TTL, the cache rebuilds naturally.

### System roles (seeded per org)

| Role | Inherits | Permissions | Deny |
|---|---|---|---|
| `super_admin` | — | `*` (global wildcard) | — |
| `org_admin` | — | `org.*` | — |
| `app_manager` | — | `org.apps.*` | — |
| `user_manager` | — | `org.users.*` | — |
| `group_manager` | — | `org.groups.*` | — |
| `auditor` | — | `org.audit.*`, `org.read` | — |
| `billing_admin` | — | `org.billing.*`, `org.read` | — |
| `member` | — | `auth.login` | — |

Custom roles can inherit from system roles and add deny rules:
```
"support_agent" inherits "user_manager"
  + allow: org.audit.read
  + deny:  org.users.delete    ← support can manage users but never delete them
```

### Token permission flow (OIDC)

```
                    ┌──────────────────┐
                    │  User logs in    │
                    │  to App X        │
                    └────────┬─────────┘
                             │
                    ┌────────▼─────────┐
                    │ Resolve user's   │
                    │ effective perms   │
                    │ (from cache or DB)│
                    └────────┬─────────┘
                             │
                    ┌────────▼─────────┐
                    │ Narrow to app:   │
                    │ user_perms ∩     │
                    │ app_allowed_perms│
                    └────────┬─────────┘
                             │
                    ┌────────▼─────────┐
                    │ Narrow to scopes:│
                    │ app_perms ∩      │
                    │ requested_scopes │
                    └────────┬─────────┘
                             │
                    ┌────────▼─────────┐
                    │ Encode in token: │
                    │ { permissions:   │
                    │   ["org.users.   │
                    │    read"] }      │
                    └──────────────────┘
```

Three-layer narrowing:
1. **User effective permissions** — what the user CAN do (from RBAC)
2. **App allowed permissions** — what the app is ALLOWED to request
3. **Requested scopes** — what the app ACTUALLY requested in this auth flow

The token carries the intersection of all three. This ensures least privilege.

### Migration path from current model

1. Create `permissions` table, seed with all current permission strings converted to dot notation
2. Create `role_permissions` table, migrate data from `roles.permissions[]` → join table rows
3. Create `role_inheritance` table (empty initially)
4. Create `app_allowed_permissions` table (empty initially — means: backfill all apps with all permissions for backward compat, then narrow)
5. Fix `application_role_mappings` to use UUID FKs
6. Update `resolve_rbac()` to use the new tables + recursive CTE
7. Add Redis caching layer
8. Drop `roles.permissions` column

Steps 1-3 are non-breaking (additive). Step 6 is the cutover. Step 8 is cleanup.

---

## 9. Decisions (resolved)

- [x] **Partition `audit_log`:** Yes, from day 1 — `PARTITION BY RANGE (created_at)` monthly. Retrofitting on a live table requires downtime; starting partitioned costs nothing.
- [x] **Partition `tokens`:** Yes, monthly by `created_at` + detach/drop old partitions past 30 days. No cold table — detaching avoids DELETE bloat and vacuum storms.
- [x] **Tenant isolation:** Both — application-level `org_id` filtering AND PostgreSQL RLS via `SET LOCAL app.current_org_id`. Defense in depth, crucial for Cloud Hosting.
- [x] **Custom permissions per org:** Yes (Tier 2), namespaced as `custom.<key>` with `org_id` column on `permissions` (NULL = system, non-NULL = org-custom).
- [x] **Resource-level permissions (ABAC/ReBAC):** Stay out of Vaultic core. Full ReBAC is a separate product domain. Let client apps enforce fine-grained ACLs using Vaultic's org/group/role claims.
- [x] **Role inheritance depth:** Cap at 3 levels (viewer → editor → admin). Deeper hierarchies are hard to audit and 3 keeps recursive CTEs tiny.
