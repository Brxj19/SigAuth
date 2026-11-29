# Feature: Organization-Level Security Policies

**Status:** Draft
**Priority:** P2 (Tier 2 — enterprise ready)
**Depends on:** Permission model rework (Tier 0), Security hardening (Tier 0), Passkeys (Tier 1)

## Overview

Enterprise customers need to enforce security policies at the organization level. When a CISO says "all employees must use MFA" or "passwords must be 12+ characters," that's an org-level policy, not a per-user setting. Currently, Vaultic has global defaults but no org-level policy override. This feature adds a policy engine that lets org admins configure security rules for their organization.

---

## Requirements

### POL-01: Password Policy (HIGH)

Each org MUST be able to configure:

| Policy | Type | Default | Range |
|---|---|---|---|
| `min_length` | int | 8 | 8–128 |
| `require_uppercase` | bool | true | — |
| `require_lowercase` | bool | true | — |
| `require_digit` | bool | true | — |
| `require_special` | bool | false | — |
| `max_age_days` | int | 0 (no expiry) | 0–365 |
| `history_count` | int | 0 (no history) | 0–24 |
| `breach_check` | bool | false | — |

- Password policy MUST be enforced at: signup, password change, password reset, admin-set password.
- If `max_age_days > 0`, the system MUST force a password change after the specified days.
- If `history_count > 0`, the system MUST reject reuse of the last N passwords (store bcrypt hashes in `password_history` table).
- If `breach_check = true`, the system MUST check the password against HIBP using k-anonymity (SEC-08 from security hardening).

### POL-02: MFA Policy (HIGH)

| Policy | Type | Default |
|---|---|---|
| `mfa_required` | bool | false |
| `allowed_mfa_methods` | list | ["totp", "webauthn"] |
| `grace_period_hours` | int | 72 |

- When `mfa_required = true`, users MUST set up MFA within the grace period.
- After the grace period, unauthenticated users without MFA MUST be redirected to MFA setup before accessing any application.
- The system MUST NOT allow disabling MFA when the org policy requires it.
- Admins MUST be able to restrict MFA to specific methods (e.g., WebAuthn only, no TOTP).

### POL-03: Session Policy (HIGH)

| Policy | Type | Default |
|---|---|---|
| `session_max_lifetime_hours` | int | 24 |
| `session_idle_timeout_minutes` | int | 60 |
| `max_concurrent_sessions` | int | 5 |
| `require_re_auth_minutes` | int | 0 (disabled) |

- Session policies override the global defaults for users in that org.
- When `max_concurrent_sessions` is exceeded, the oldest session MUST be terminated.
- `require_re_auth_minutes` forces re-authentication for sensitive operations (e.g., changing password, adding MFA).

### POL-04: IP Allowlist (MEDIUM)

- Org admins MUST be able to define an IP allowlist (CIDR ranges).
- When enabled, authentication attempts from IPs not in the allowlist MUST be rejected.
- The allowlist MUST support both IPv4 and IPv6 CIDR notation.
- The admin console and SCIM endpoints SHOULD also respect the IP allowlist.
- There MUST be a bypass mechanism (e.g., the super admin can always access).

### POL-05: Login Restrictions (MEDIUM)

| Policy | Type | Default |
|---|---|---|
| `allowed_email_domains` | list | [] (all allowed) |
| `block_personal_emails` | bool | false |
| `require_email_verification` | bool | true |
| `lockout_threshold` | int | 5 |
| `lockout_duration_minutes` | int | 30 |

- `allowed_email_domains`: only emails from these domains can sign up (e.g., `["acme.com", "acme.org"]`).
- `block_personal_emails`: reject gmail.com, yahoo.com, etc. (use a maintained list).
- Lockout settings override the global defaults.

### POL-06: Policy Storage (MEDIUM)

- Policies MUST be stored in an `org_policies` table (1:1 with orgs, JSONB column for flexible policy storage).
- The system MUST merge org policies with global defaults: org policy wins when set, global default fills gaps.
- Policies MUST be cached in Redis (key: `policies:{org_id}`, TTL: 5 minutes).
- Policy changes MUST be audited.

### POL-07: Policy API (MEDIUM)

- `GET /api/v1/admin/orgs/{org_id}/policies` — returns effective policies (merged with defaults).
- `PUT /api/v1/admin/orgs/{org_id}/policies` — updates org-level policies (org admin or super admin).
- `GET /api/v1/admin/policies/defaults` — returns global defaults (super admin).
- `PUT /api/v1/admin/policies/defaults` — updates global defaults (super admin).

---

## Out of Scope

- Conditional access policies (require MFA from new devices, block from certain countries) — Tier 3
- Risk-based authentication (adaptive MFA based on risk score) — Tier 3
- Policy templates ("SOC 2", "HIPAA") — Tier 3
- Policy audit reports — Tier 3

---

## Decisions (resolved)

- [x] **Storage format:** Dedicated typed columns in `org_security_policies` (matches data-model.md §3). Type-safe, check-constrained, indexable, directly maps to Pydantic schemas.
- [x] **Hard blocks vs configurable:** Hard blocks by default for security enforcement, with an optional `audit_only` / grace-period mode specifically for MFA enforcement and password policy rollouts so admins can measure impact before locking users out.
- [x] **Retroactive stricter policy:** Enforce on next login with a configurable grace period (e.g., `mfa_grace_period_days = 7`). Users without MFA are prompted to enroll on login (allowed to skip until deadline, then hard-blocked). Never silently invalidate existing passwords until next login/change.
