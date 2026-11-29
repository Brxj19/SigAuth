# Vaultic Agent Instructions

## Mission

Build **Vaultic**: an open-source identity platform providing OIDC/OAuth2 authorization, SAML federation, MFA, fine-grained RBAC, AI agent delegation tokens, and multi-tenant organization management. Apache 2.0 core with `ee/` commercial modules.

Vaultic is not a fork of Keycloak, Auth0, or any existing identity provider. Use those only as behavioral references. Independently implement the product.

## Product and architecture baseline

- **Backend:** Python 3.12+, FastAPI, async SQLAlchemy 2 with asyncpg, PostgreSQL 16, Redis 7, Alembic, Pydantic Settings, structlog.
- **Admin console:** React 18, Vite 5.4, Tailwind CSS, Axios. All admin frontend work goes in `frontend/`.
- **Hosted auth pages:** Jinja2 SSR templates with minimal vanilla JS in `backend/app/templates/`. NOT React — these are server-rendered pages served from FastAPI.
- **Identity protocol layer:** OIDC Authorization Code + PKCE, RS256 JWT, refresh token rotation, TOTP MFA, bcrypt-12, browser SSO cookies, SAML 2.0 (pysaml2), RFC 8693 token exchange for AI agent delegation.
- **Data:** PostgreSQL for all persistent data; Redis for sessions, cache, rate limiting, and background jobs (ARQ).
- **Operations:** Docker Compose for local/small-team deployment; production target is AWS (ECS/Fargate + RDS + ElastiCache).
- **Multi-tenancy:** Organizations with groups, roles, permissions, per-app group/role assignments. PostgreSQL RLS + application-level `org_id` filtering.
- **License:** Apache 2.0 core; `ee/` directory for commercial features (SAML, SCIM, advanced audit, custom domains).

## Canonical monorepo layout

```text
vaultic/
├── backend/                       # FastAPI identity server
│   ├── app/
│   │   ├── routers/              # route modules (auth, users, orgs, apps, roles, etc.)
│   │   ├── services/             # use-case logic
│   │   ├── models/               # SQLAlchemy ORM
│   │   ├── schemas/              # Pydantic request/response
│   │   ├── middleware/           # auth, CORS, rate limiting
│   │   ├── utils/                # crypto, tokens, helpers
│   │   ├── templates/            # Jinja2 hosted auth pages
│   │   ├── config.py             # Pydantic Settings
│   │   ├── database.py           # async engine + session
│   │   └── main.py               # FastAPI app factory
│   ├── alembic/                   # migrations
│   ├── scripts/                   # seed, management commands
│   └── tests/
├── frontend/                      # React 18 admin console (Vite + Tailwind)
│   └── src/
│       ├── api/                   # Axios client
│       ├── components/            # shared UI components
│       ├── contexts/              # React contexts (auth, theme)
│       ├── hooks/                 # custom hooks
│       ├── layouts/               # page layouts
│       ├── pages/                 # route pages
│       └── utils/                 # helpers
├── ee/                            # commercial modules (SAML, SCIM, etc.)
├── clients/                       # SDK examples and client apps
├── infra/                         # Docker Compose, Dockerfiles, nginx
├── specs/                         # feature specs (36 features, 4 tiers)
├── research/                      # research notes
├── doc/                           # documentation
├── AGENTS.md
├── CLAUDE.md
├── Makefile
└── README.md
```

## Core invariants

1. **Standards first:** OIDC, OAuth 2.1, SAML 2.0, RFC 8693 — implement the RFCs, don't invent custom protocols.
2. **Tenant isolation is absolute:** every query that touches user data MUST filter by `org_id`. No cross-tenant data leakage under any circumstances. Child resources are always scoped to their parent.
3. **Deny by default:** a missing identity, inactive account, unverified email, or ambiguous role never grants access. Fail closed.
4. **Secrets stay secret:** never log tokens, passwords, signing keys, client secrets, or session cookies. Use `html.escape()` for all dynamic values in templates. CSRF tokens on all state-changing forms.
5. **Cryptography is non-negotiable:** RS256 for JWTs, bcrypt-12 for passwords, CSPRNG for all tokens/codes, constant-time comparison for secrets, Ed25519 for license keys.
6. **Tokens have limits:** access tokens default 15min, refresh tokens 7 days with rotation, delegation tokens max 8 hours and non-refreshable. All tokens carry `jti` for revocation.
7. **Audit everything:** permission changes, credential changes, login events, token issuance, admin actions, and agent delegations produce immutable audit events.
8. **Vertical slices over scaffolding:** prefer small, working, tested features over broad implementations that don't work end to end.
9. **Modular monolith:** no premature service decomposition. Clear module boundaries inside one FastAPI app.
10. **No dependency without justification:** don't add a dependency, database extension, or cloud service without explaining why in the PR summary.

## Quality gates

Before declaring a task complete:

1. Run targeted tests first, then the relevant full test suite where practical.
2. Run formatter and linter for every changed language (ruff for Python, eslint/prettier for frontend).
3. Add or update tests for all bug fixes and user-visible behavior.
4. For auth/OIDC changes, verify token issuance, validation, refresh, and revocation flows.
5. For hosted pages, verify accessibility (WCAG 2.1 AA), keyboard navigation, and responsive behavior down to 320px.
6. For permission changes, test read/write/admin/unauthenticated/wrong-org/inactive-user/unverified-email cases.
7. For data migrations, test forward migration and document rollback behavior.
8. Summarize changed files, validation commands, known limitations, and follow-up work.

## Definition of permissions

Use these semantic roles consistently:

| Role | Allows | Does not allow |
|---|---|---|
| `viewer` | Browse org settings, view users/apps/roles (read-only) | Modify anything |
| `member` | Everything in viewer; manage own profile, own MFA, own sessions | Manage other users, apps, or org settings |
| `manager` | Everything in member; manage users, apps, roles, groups within their org | Change org billing, SAML config, or platform settings |
| `admin` | Everything in manager; org billing, SAML, branding, audit log, webhooks | Platform-level administration |
| `platform_admin` | Global administration across all orgs | Implicit access to user credentials or tokens |

## Implementation workflow

### For small, localized tasks

Work directly when the change is isolated, has one clear owner area, and can be validated locally.

Examples: a template XSS fix, a token expiry bug, one migration, a focused unit test, documentation correction.

### For medium or high-risk tasks

Use the subagent workflow below when the task affects authentication, authorization, OIDC/OAuth/SAML protocol, token issuance, delegation, MFA, persistence, multi-tenancy, migrations, or production operations.

Do not start implementation before an explorer or domain expert has mapped the affected files and acceptance criteria, unless the user explicitly asks for a quick narrow patch.

## Explicit subagent orchestration plan

### Phase A — Discover

Spawn in parallel, read-only:

1. **`vaultic-explorer`**
   - Map relevant modules, data flow, current conventions, tests, and architectural constraints.
   - Return evidence with file paths, not guesses.

2. **`vaultic-identity`** for OIDC, OAuth, SAML, JWT, token exchange, MFA, session management, or delegation tokens.
   - Identify protocol compliance requirements, token lifecycle, and claim semantics.
   - Flag spec deviations and interoperability risks.

3. **`vaultic-security`** for auth, authorization, paths, tenant isolation, secrets, input parsing, CSRF, XSS, or new endpoints.
   - Produce a concise threat model: assets, trust boundaries, abuse cases, required controls.

Do not run write-capable agents in Phase A.

### Phase B — Plan and contract

The parent agent synthesizes findings into:

- Precise user story
- API and domain contract
- Authorization matrix
- Affected packages
- Migration/data impact
- Failure and rollback handling
- Test matrix
- Explicit non-goals

### Phase C — Implement

Spawn no more than two write-capable agents in parallel unless their file ownership is completely disjoint.

- **`vaultic-backend`** owns API routes, services, models, migrations, and middleware changes.
- **`vaultic-frontend`** owns `frontend/` (React admin console), Tailwind, Axios, and frontend tests.
- **`vaultic-identity`** owns OIDC/OAuth/SAML protocol code, token issuance, Jinja2 hosted auth templates, and MFA flows.
- **`vaultic-operations`** owns Docker Compose, Dockerfiles, nginx, CI, Makefile, and deployment docs.

Each implementation agent must restrict modifications to agreed ownership boundaries and report changed files, commands run, and unresolved risks.

### Phase D — Integrate and review

After implementation agents finish:

1. Parent agent resolves integration boundaries and runs the combined test suite.
2. Spawn **`vaultic-qa`** to inspect the diff and test evidence for correctness, regression coverage, and release readiness.
3. Spawn **`vaultic-security`** again for high-risk changes only; it reviews the actual diff rather than just the plan.
4. Parent agent fixes confirmed issues, reruns affected tests, and reports the final evidence.

### Recommended subagent prompt

```text
Spawn the codebase explorer, identity protocol expert, and security reviewer in parallel for <feature>. They must stay read-only and return: relevant files, current behavior, risks, acceptance criteria, and tests. Wait for all findings, synthesize an implementation plan, and do not change code until the plan is complete.
```

### Never parallelize these without strict ownership

- Multiple agents editing the same migration chain.
- Multiple agents changing the same authorization/policy module.
- Multiple agents modifying OIDC/OAuth protocol endpoints.
- Multiple agents editing token issuance or validation logic.
- Multiple agents editing Docker Compose or nginx configuration.
- Broad formatting/refactoring mixed with functional changes.

## Identity protocol rules

- Implement OIDC Authorization Code + PKCE as the primary flow. All other grant types (client_credentials, refresh_token, urn:ietf:params:oauth:grant-type:token-exchange) are additive.
- JWTs MUST use RS256 with auto-rotated signing keys exposed at `/.well-known/jwks.json`.
- The `/.well-known/openid-configuration` endpoint MUST accurately reflect all supported features.
- Token claims MUST follow OIDC Core: `iss`, `sub`, `aud`, `exp`, `iat`, `nonce`, `auth_time`, `at_hash`.
- Delegation tokens (RFC 8693) carry `act` claim with agent identity; `sub` remains the human user.
- Refresh tokens MUST rotate on every use. The old token MUST be invalidated.
- SAML 2.0 responses MUST be signed. XML signature verification MUST use `pysaml2`, not custom parsing.
- Never construct SAML assertions manually. Never parse XML with `ElementTree` without defusing.

## Security rules

- Secrets only enter through environment variables or `.env` files; never commit production secrets.
- Hash passwords with bcrypt cost 12. Hash API keys and tokens for storage; show plaintext only once.
- Use CSRF protection for all state-changing browser requests (hosted pages and admin API).
- Hosted auth pages MUST set `Content-Security-Policy` restricting script sources.
- Rate-limit login attempts, token endpoints, MFA verification, password reset, and signup.
- Validate redirect URIs against registered patterns. Never allow open redirects.
- All user-facing error messages MUST be generic. Never expose internal state, stack traces, or database errors.
- Never log credentials, authorization headers, tokens, passwords, or signing keys.
- Every administrative action MUST have authorization checks and audit events.

## Frontend rules (Admin Console)

- React 18 with Vite 5.4 and Tailwind CSS. All work in `frontend/`.
- API calls through Axios with interceptors for auth token injection and 401 handling.
- Keep pages in `frontend/src/pages/`, shared components in `frontend/src/components/`.
- Render untrusted content safely. Use text rendering by default; sanitize any rich preview.
- Provide loading, empty, error, and unauthorized states for every data view.
- Responsive design; accessible (WCAG 2.1 AA); keyboard-navigable.

## Completion report template

```text
## Completed
- <behavior delivered>

## Key implementation decisions
- <decision and reason>

## Validation
- `<command>` — <result>

## Security / operations impact
- <controls added or none>

## Follow-ups
- <known limits, migration, or next slice>
```

## Phase delivery and Git completion rule

At the end of every completed phase, complete the full Git delivery workflow unless a required check prevents it.

### Required sequence

1. Inspect the final working tree; ensure only phase-related changes are included.
2. Run formatter, linter, type checker, and tests.
3. Run a final review against `origin/main`.
4. Stage only the intended files.
5. Create a clean Conventional Commit-style commit.
6. Push the feature branch to `origin`.
7. Create a pull request targeting `main`.
8. Wait for required checks.
9. STOP — ask the user before merging.

### Safety rules

- Never merge when CI checks are failing.
- Never bypass branch protection or required reviews.
- Never force-push to `main`.
- Never merge a PR containing unrelated files, secrets, generated artifacts, or unfinished work.
- Use squash merge unless the user explicitly requests another strategy.
- Use `git push --force-with-lease` only when rebasing a feature branch requires it.
- Do not self-approve a PR when repository rules require independent approval.
- Never delete the local feature branch until the PR is confirmed merged.

### Required final report

```text
Git delivery
- Feature branch:
- Commit SHA:
- Commit message:
- Pull request URL:
- Validation checks:
- Merge method:
- Current branch:
- Working tree clean: yes/no
- Any blocker:
```
