# Vaultic — Open Questions Decisions

**Date:** 2026-11-29
**Scope:** All 111 open questions across `specs/PRODUCT_SPEC.md`, `specs/architecture/data-model.md`, and all 34 feature specs in `specs/features/*/spec.md`, grounded in `research/01`–`06`.

---

## 1. Product Strategy (`specs/PRODUCT_SPEC.md`)

1. **License (Apache 2.0 vs AGPL-3.0):** **Apache 2.0 for core OSS**, with enterprise/paid features (enterprise SAML connections, SCIM, custom domains, SIEM export) in a separate commercial/source-available module (`ee/`). Removes ZITADEL-style AGPL adoption friction for commercial teams while protecting enterprise revenue.
2. **Company name / umbrella brand:** Keep **deferred** until after Tier 1 ships. Ship under `Vaultic` (`vaultic-dev` GitHub org) so branding never blocks engineering.
3. **Hosted auth pages (SSR HTML vs lightweight SPA):** **Server-rendered HTML (Jinja2)** with minimal progressive-enhancement vanilla JS (only for WebAuthn/Passkeys, password strength meter, and copy buttons). Zero framework bundle, strict CSP compliance, fastest TTFB, and straightforward per-org theming.
4. **Admin console (keep React vs move to SolidJS):** **Keep React 18** for Tier 0–1. The market window is 12–18 months and the React console already exists; rewriting delays launch for zero user-visible differentiation. Revisit only if sharing a design-system package across products later.
5. **Cloud hosting (when & which provider):** Launch **after Tier 1 + Tier 2 org policies/custom domains are stable** (follow the revenue sequence: OSS -> Enterprise SSO -> Managed Cloud). Start on **AWS** (ECS/Fargate or EKS + RDS Postgres + ElastiCache) for enterprise credibility, regional data residency (`ap-south-1` for India DPDPA, `eu-central-1` for GDPR, `us-east-1` for US), and SOC 2 path. Use Fly.io/Railway only for a low-cost public sandbox demo.

---

## 2. Architecture & Data Model (`specs/architecture/data-model.md`)

1. **Partition `audit_log` monthly?** **Yes, from day 1** (declarative `PARTITION BY RANGE (created_at)`). Retrofitting partitioning onto a multi-million-row live table requires downtime; starting partitioned costs almost nothing and makes retention/archival a clean `DETACH PARTITION`.
2. **Partition `tokens` vs purge to cold table?** **Partition monthly by `created_at` + purge/detach old partitions** past 30 days. Do not move expired tokens to a cold table — detaching/dropping expired partitions avoids `DELETE` bloat and vacuum storms.
3. **PostgreSQL RLS vs application-level `org_id` filtering?** **Both (defense in depth).** Keep explicit `org_id` filters in every repository query, AND enforce PostgreSQL RLS via `SET LOCAL app.current_org_id` in the DB session dependency. Crucial once multi-tenant Cloud Hosting launches.
4. **Custom permissions per org (Tier 2)?** **Yes, namespaced** as `custom.<key>` (or `<app_slug>.<action>`) with an `org_id` column on `permissions` (`NULL` = system permission, non-NULL = org-custom). Keeps the system namespace collision-free while letting B2B apps (like RevForge) register app-specific permissions.
5. **Resource-level permissions (ABAC vs ReBAC) (Tier 2+)?** **Stay out of Vaultic core; use lightweight ABAC/claims if needed, never full ReBAC.** Full ReBAC (Zanzibar/SpiceDB) is a separate product domain and violates the "do one thing: identity" anti-goal. Let client apps enforce fine-grained resource ACLs using Vaultic's org/group/role claims.
6. **Role inheritance max depth (5 vs 3)?** **Cap at 3 levels** (e.g., `viewer` -> `editor` -> `admin`). Deeper hierarchies are hard for admins to reason about or audit, and 3 levels keeps recursive CTEs tiny.

---

## 3. Tier 0 — Foundation

### `specs/features/rebrand/spec.md`
1. **Change DB name from `sigauth` to `vaultic`?** **Default to `vaultic` for fresh installs**, read DB name solely from `DATABASE_URL`, and document keeping `sigauth` as valid for existing deployments (no forced DB rename migration).
2. **Namespace all Redis keys under `vaultic:`?** **Yes — namespace every single key** (`vaultic:session:`, `vaultic:rate_limit:`, `vaultic:auth_state:`, `vaultic:mfa_challenge:`, `vaultic:perms:`). Essential for self-hosters sharing a Redis instance across services.

### `specs/features/security-hardening/spec.md`
1. **Support CSP reporting (`report-uri` / `report-to`)?** **Support an optional config env var (`CSP_REPORT_URI`)** that appends the directive only when configured. Zero complexity by default, production-ready when operators want it.
2. **Send failed login email notifications?** **Only on lockout or suspicious/new-device threshold**, not on every single typo. Alerting on every failed attempt enables email-bombing harassment; alerting on account lockout (`max_failed_login_attempts` hit) gives high-signal security UX.
3. **HaveIBeenPwned check opt-out for air-gapped deployments?** **Yes, make it configurable** (`PASSWORD_HIBP_ENABLED=true|false`, using k-anonymity SHA-1 prefix API when enabled) with a graceful fail-open/logged warning on network timeout. Do not ship the multi-GB HIBP dataset; allow air-gapped admins to disable it cleanly or point to a local mirror URL.

### `specs/features/oidc-compliance/spec.md`
1. **Should consent records expire?** **Yes, configurable per org/app with a 1-year default** (or immediately invalidated if the app requests new scopes beyond previously granted scopes).
2. **Should first-party apps skip consent?** **Yes, via an explicit `is_first_party` boolean flag** on `applications` (only settable by org/platform admins, default `false`).
3. **Run official OpenID Conformance Suite in CI?** **Run it on release branches / nightly CI** (Dockerized OpenID Foundation suite), not on every PR commit.

### `specs/features/hosted-pages/spec.md`
1. **SSR HTML (Jinja2) vs lightweight SPA?** **Jinja2 SSR + minimal vanilla JS** (consistent with `PRODUCT_SPEC.md`).
2. **Replace Lottie (~100KB) with CSS?** **Yes, replace completely with pure CSS animations/SVG.** Drops ~100KB from the critical path and removes an unnecessary third-party JS dependency on auth pages.
3. **Dark mode (`prefers-color-scheme`)?** **Yes**, support `prefers-color-scheme` by default via CSS variables, with an org-branding override (`auto` | `light` | `dark`) so orgs with a specific brand palette do not clash.

### `specs/features/observability/spec.md`
1. **`structlog` vs stdlib `logging` JSON?** **Use `structlog`** (configured to also route stdlib/uvicorn loggers through the same JSON processor). Context-bound fields (`request_id`, `org_id`, `user_id`) are cleaner and less error-prone.
2. **Separate log stream for request/response vs app events?** **Single stdout JSON stream with a `log_type` field (`"access"` vs `"app"`).** Container-native log collectors route by JSON field without juggling multiple files.

### `specs/features/test-suite/spec.md`
1. **`testcontainers-python` vs Docker Compose services?** **Use existing Docker Compose services locally and GitHub Actions `services:` in CI** (controlled via `TEST_DATABASE_URL` / `TEST_REDIS_URL`). Faster startup and avoids Docker-in-Docker issues.
2. **E2E tests against Docker Compose stack vs pytest-started `uvicorn`?** **Docker Compose stack in CI** (tests the real built image, migrations, proxy, and Redis together), with an optional `E2E_BASE_URL` env var so devs can point Playwright at a local `uvicorn`.

### `specs/features/ci-cd/spec.md`
1. **`testcontainers` vs GitHub Actions service containers?** **GitHub Actions service containers** (`postgres:16`, `redis:7`) — faster, native caching, zero DinD overhead.
2. **Add `.pre-commit-config.yaml`?** **Yes (opt-in, not blocking CI)** with `ruff`, `ruff-format`, and `eslint`/`prettier`.
3. **Coverage threshold ramp-up?** **Start at 60% in CI immediately** and ratchet up (`60% -> 70% -> 80%`) per milestone so CI prevents regressions without blocking early refactors.

---

## 4. Tier 1 — Market Entry

### `specs/features/social-login/spec.md`
1. **Auto-linking by email configurable per org?** **Yes, default `false` (require verified email + explicit confirmation/password re-auth)**, with an org toggle to allow auto-linking *only* when the provider guarantees `email_verified: true` (e.g., Google, Microsoft — never blindly trust unverified GitHub emails). Prevents pre-account takeover attacks.
2. **Default group for social-created users?** **Yes, optional `default_group_id` on the org (or per identity provider)**, defaulting to the org's `members` group if configured.
3. **Rate limit on social callback endpoint?** **Yes — strict IP-based rate limit** (e.g., 30 req/min/IP) plus mandatory single-use signed/Redis-backed `state` + PKCE validation to reject forged or replayed callbacks cheaply.

### `specs/features/saml/spec.md`
1. **`python3-saml` vs `pysaml2`?** **Use `pysaml2`.** Because Vaultic needs both SAML IdP and inbound SP federation, `pysaml2` supports both roles natively and receives active security maintenance. Strictly enforce `defusedxml` / hardened XML parsing.
2. **Bill per SAML connection vs per-org?** **Per SAML connection ($50–75/connection/month)**, matching WorkOS's proven model while undercutting their $125 price point.
3. **Dedicated SP signing key pair vs reuse JWT keys?** **Dedicated SAML signing/encryption key pair (per org or separate key purpose).** Never reuse OIDC JWT signing keys for SAML XML signatures — separates rotation schedules, certificate formats (X.509), and blast radius.

### `specs/features/webhooks/spec.md`
1. **Background worker: Celery vs ARQ vs `asyncio.create_task`?** **Use ARQ (Redis-backed async worker).** Fits FastAPI's async codebase and existing Redis stack, survives API process restarts, and avoids Celery's heavy sync/broker boilerplate.
2. **Fan-out vs batched webhook payloads?** **Fan-out (1 event = 1 delivery per subscribed webhook)** with a clear idempotency `event_id` and HMAC signature. Standard across Stripe, GitHub, Clerk, and WorkOS.
3. **Per-endpoint delivery rate limit?** **Yes, concurrency cap + token-bucket limit per webhook endpoint** (e.g., max 5 in-flight / 20 req/s per endpoint) plus circuit-breaking after consecutive dead deliveries so one slow receiver cannot starve the worker queue.

### `specs/features/passkeys/spec.md`
1. **Require re-authentication to register a passkey?** **Yes — require recent authentication** (e.g., within the last 5 minutes, otherwise prompt for password or existing MFA/passkey) to block session-hijack persistence.
2. **Treat synced vs device-bound passkeys differently?** **Allow both by default**, store `backup_eligible` / `backup_state` + `aaguid` in `user_mfa_methods.metadata`, and expose an org security policy toggle (`require_device_bound_passkeys`) for regulated enterprises.
3. **Distinguish passkey types in `amr` claim?** **Yes, follow RFC 8176**: emit `["hwk", "user"]` for device-bound/hardware security keys and `["swk", "user"]` for synced passkeys (`backup_state=true`), plus `"mfa"` when user verification (`uv=true`) was performed.

### `specs/features/sdk-js/spec.md`
1. **Support both redirect and popup login?** **Redirect-first in v1; add popup as optional helper only if requested.** Redirect + PKCE works everywhere (including mobile webviews and Safari ITP); popups suffer COOP/COEP and mobile-browser breakage.
2. **`@vaultic/react` separate package vs subpath export?** **Separate package (`@vaultic/react`)** depending on `@vaultic/sdk`. Keeps `@vaultic/sdk` zero-React-dep for Node, Vue, Svelte, SolidJS, and vanilla JS users.
3. **ESM-only vs dual ESM+CJS?** **Ship dual ESM + CJS** (trivial with `tsup` / `unbuild`) to avoid breaking older Node/Jest/CJS projects.

### `specs/features/sdk-python/spec.md`
1. **Async-first (`httpx`) vs sync-first (`requests`)?** **Built on `httpx` with both `AsyncVaulticClient` and `VaulticClient` (sync).** Covers FastAPI/RevForge (async) and Django/Flask/CLI (sync) with a single dependency and identical API surface.
2. **Admin API client auth: API keys vs OAuth2 client credentials?** **OAuth2 `client_credentials` as primary**, with scoped organization API keys (service account tokens) supported as a convenience wrapper.
3. **Package name `vaultic` vs `vaultic-python`?** **Reserve and publish as `vaultic`** on PyPI (`import vaultic`). Fall back to `vaultic-sdk` only if `vaultic` is already taken on PyPI.

### `specs/features/org-branding/spec.md`
1. **Branding per-org vs per-application?** **Per-org in Tier 1**, with optional per-app override fields (`logo_url`, `primary_color`) added cleanly in Tier 2+ if needed (inherit from org when `NULL`).
2. **Logo storage: local filesystem vs S3 from day one?** **Storage abstraction interface (`StorageBackend`) with local filesystem default for self-hosted** (accepting strictly validated raster PNG/WebP/JPEG — never serve raw user-uploaded SVG to avoid XSS) and S3/R2 driver for cloud/HA deployments.
3. **Branding API under `/admin/` vs public/app-level read?** **Writes under `/api/v1/orgs/{org}/branding` (admin-authenticated); public read endpoint (`GET /api/v1/public/orgs/{slug}/branding` or embedded in SSR hosted pages)** returning only non-sensitive visual fields (logo, colors, display name).

### `specs/features/email-templates/spec.md`
1. **"Powered by Vaultic" footer removable on paid plans?** **Yes — removable on Pro/Enterprise Cloud** (and configurable in self-hosted OSS so self-hosters aren't alienated).
2. **Configurable via API vs file-only in Tier 1?** **File-based defaults + DB-backed per-org overrides via API for safe fields (subject, intro text, CTA label, footer)** — do NOT allow arbitrary untrusted Jinja2 template execution from user API input (SSTI risk); use strict sandboxed/mustache-style variable substitution (`{{user_name}}`, `{{action_url}}`).
3. **MailHog vs MailPit for local dev?** **MailPit.** Actively maintained, faster, cleaner REST API for automated E2E email-token tests, and drop-in SMTP compatible.

### `specs/features/dev-docs/spec.md`
1. **Astro Starlight vs Docusaurus vs MkDocs Material?** **Astro Starlight.** Fast, minimal JS, great dark mode + built-in search, easy OpenAPI/code tabs, and modern developer-tool aesthetic.
2. **Docs in main monorepo (`docs/`) vs separate `vaultic-docs` repo?** **Main monorepo (`docs/`)** with path-filtered CI deployment so docs PRs stay atomic with API/feature PRs.
3. **API reference auto-generated vs hand-written?** **Hybrid:** auto-generate endpoint/schema reference directly from FastAPI's `openapi.json` (Scalar or Starlight OpenAPI plugin), and hand-write conceptual guides, quickstarts, and integration tutorials.

---

## 5. Tier 2 — Enterprise Ready

### `specs/features/scim/spec.md`
1. **SCIM tokens separate vs same API token infrastructure?** **Dedicated `scim_tokens` table (or distinctly scoped `token_type="scim"`) bound to a single `org_id` + `identity_provider_id`**, hashed at rest, shown once, rotatable with zero-downtime overlap. Never allow SCIM bearer tokens to access non-SCIM Admin APIs.
2. **SCIM path `/scim/v2/` vs `/api/v1/scim/`?** **Use `/scim/v2/`** (scoped per org via token or `/orgs/{org_slug}/scim/v2/`). Enterprise IdPs (Okta, Entra ID) expect standard `/scim/v2/Users` and `/scim/v2/Groups` paths.
3. **Handling Okta SCIM quirks?** **Normalize in a thin SCIM PATCH adapter layer**: accept both RFC 7644 path-less `value` objects (`{"op": "replace", "value": {"active": false}}`) and dotted paths, handle case-insensitive `op` values (`Replace`/`Add`/`Remove`), and support `Groups` push idempotently. Add Okta/Entra fixture payloads to integration tests.

### `specs/features/custom-domains/spec.md`
1. **Caddy vs Traefik vs Nginx for reverse proxy?** **Caddy** for on-demand TLS/ACME on custom domains (`on_demand_tls` with an `ask` verification endpoint against Vaultic API so attackers cannot exhaust Let's Encrypt rate limits). Document Nginx/Traefik configs for self-hosters who bring their own ingress.
2. **Subdomain (`auth.acme.com`) vs apex/full domain?** **Support any valid FQDN via CNAME (typically `auth.acme.com`)**, with DNS TXT ownership verification before provisioning TLS. Do not force a specific subdomain name.
3. **Transition period when OIDC issuer changes?** **Support a dual-issuer grace window (e.g., 30 days)**: expose the new custom-domain `iss` on the custom domain while keeping the legacy issuer URL active and verifiable until the org flips an `enforce_custom_issuer` switch.

### `specs/features/org-policies/spec.md`
1. **JSONB vs dedicated columns?** **Dedicated typed columns** in `org_security_policies` (matches `data-model.md` §3). Type-safe, check-constrained, indexable, and directly maps to Pydantic schemas.
2. **Hard blocks vs configurable (block vs warn)?** **Hard blocks by default for security enforcement**, with an optional **`audit_only` / grace-period mode** specifically for MFA enforcement and password policy rollouts so admins can measure impact before locking users out.
3. **Retroactive stricter policy on existing users?** **Enforce on next login with a configurable grace period** (e.g., `mfa_grace_period_days = 7`): users without MFA are prompted to enroll on login (allowed to skip until deadline, then hard-blocked into mandatory enrollment before issuing app tokens). Never silently invalidate existing passwords until next login/change.

### `specs/features/user-import/spec.md`
1. **Large imports: background queue vs async streaming?** **ARQ background job** (`POST /import` returns `202` + `job_id`, poll status + downloadable per-row error CSV). Avoids HTTP timeouts and memory spikes on 10K+ user imports.
2. **Multipart file upload vs base64 JSON?** **Multipart `multipart/form-data` file upload** (with strict max file size, e.g., 10MB). Base64 bloats payloads by 33% and buffers the entire file in JSON memory.
3. **Export memberships/roles as nested JSON vs flattened CSV?** **Support both formats explicitly**: `format=json` (nested `groups` and `roles` arrays — lossless) and `format=csv` (semicolon-delimited `groups` / `roles` columns with CSV formula-injection escaping).

### `specs/features/audit-export/spec.md`
1. **Hash chain: SHA-256 vs HMAC-SHA-256?** **HMAC-SHA-256** with a dedicated server-side `AUDIT_CHAIN_SECRET` (rotated via key ID `kid` stored per row). Plain SHA-256 allows anyone with DB write access to rewrite the chain from row 1; HMAC requires possessing the off-DB secret too.
2. **SIEM webhook delivery separate from regular webhooks?** **Yes — separate destination type/queue** with higher batching/throughput, dedicated retry/backoff policy, and standardized formats (CEF / JSON lines / Datadog / Splunk HEC) so SIEM bursts never delay user-lifecycle webhooks.
3. **"Legal hold" feature?** **Yes, a `legal_hold: bool` flag on `organizations`** checked by retention/purge jobs (skips detaching/deleting `audit_log` partitions or rows for orgs under legal hold). Tiny cost, high enterprise compliance value.

### `specs/features/sdk-go/spec.md`
1. **Module path `github.com/vaultic-dev/vaultic-go` vs `go.vaultic.dev/sdk`?** **Use `github.com/vaultic-dev/vaultic-go`.** Zero DNS infrastructure fragility and universally trusted by Go devs and corporate proxies.
2. **Minimum Go version (1.21 vs 1.22)?** **Go 1.22+** (enhanced `http.ServeMux` routing ergonomics + `log/slog`).
3. **Vendor JWKS parsing vs `lestrrat-go/jwx`?** **Depend on `lestrrat-go/jwx/v2` (or `MicahParks/keyfunc` + `golang-jwt/jwt/v5`).** Never hand-roll cryptographic signature/JWKS parsing in an auth SDK.

### `specs/features/sdk-react/spec.md`
1. **Headless components: render props vs slots vs compound components?** **Hooks (`useVaultic`, `useUser`, `useOrg`, `usePermissions`) + compound components** (`<OrgSwitcher.Root>`, `<OrgSwitcher.Trigger>`, etc., matching Radix/Kobalte idioms).
2. **`@vaultic/react/next` subpath vs `@vaultic/next` package?** **Start as `@vaultic/react/next` subpath export** (keeps versioning synchronized); split into `@vaultic/next` only if Next.js server/middleware adapters diverge significantly.
3. **Org switcher: full-page redirect vs background token exchange?** **Background token exchange (refresh token with target `org_id` parameter) when switching within an active session**, falling back to full OIDC redirect only if the target org requires step-up auth (e.g., org-enforced MFA or SAML SSO).

### `specs/features/admin-analytics/spec.md`
1. **Materialized views vs dedicated `dashboard_metrics` rollup table?** **Dedicated `dashboard_metrics` (hourly/daily rollup) table** updated incrementally by ARQ cron. Survives `audit_log` partition archival (materialized views lose history once old partitions are detached) and supports fast per-org queries.
2. **React page in admin SPA vs standalone page?** **React page inside the existing admin SPA** — consistent navigation, auth, RBAC, and zero extra deployment artifact.
3. **Trend detection (z-score) overengineering for Tier 2?** **Yes — skip statistical anomaly detection in Tier 2.** Ship clear period-over-period deltas (`+12% vs last 7d`) and simple threshold alerts (e.g., failed-login spike) first.

### `specs/features/backchannel-logout/spec.md`
1. **Sync vs async back-channel logout delivery?** **Short-timeout best-effort parallel dispatch (e.g., 2s timeout) + ARQ retry queue for failures**, always revoking Vaultic's own session & refresh tokens synchronously first.
2. **Logout Token include both `sub` AND `sid`?** **Yes — include both `sub` and `sid`** (per OpenID Back-Channel Logout 1.0 §2.4) to maximize relying-party compatibility.
3. **Surface failed deliveries to admin?** **Yes — log every failure to `audit_log` and show recent delivery failures in the Application detail view** (with manual retry), since silent failure leaves stale downstream sessions open.

---

## 6. Tier 3 — Scale & Differentiation

### `specs/features/magic-link/spec.md`
1. **Store magic link tokens in Redis vs DB?** **Database (`magic_link_tokens`, hashed with SHA-256, short TTL 10–15 min, single-use `used_at`)** + purge job. Survives Redis restarts and integrates cleanly with transactional audit trails.
2. **Auto-poll for cross-tab completion?** **Only as an opt-in UX tied to a same-browser session nonce (never cross-device unauthenticated polling)** — otherwise an attacker can perform session fixation by triggering a magic link on their browser and tricking a victim into clicking it. Prefer a 6-digit OTP code for cross-device flows.
3. **6-digit "magic code" alternative?** **Yes — include a 6-digit OTP code in the same email** (rate-limited to 5 attempts, short TTL). Solves cross-device login and corporate email link-scanners (SafeLinks/Proofpoint) that pre-fetch and consume magic links.

### `specs/features/sms-auth/spec.md`
1. **Built-in SMS provider vs bring-your-own?** **Pluggable provider interface (`SmsProvider`) with lightweight HTTP-based Twilio + AWS SNS + generic webhook adapters** (using `httpx` directly instead of heavy vendor SDKs; self-hoster supplies credentials).
2. **Searchable phone numbers while encrypted at rest?** **Store `phone_encrypted` (AEAD/Fernet) + `phone_hmac` (HMAC-SHA-256 of normalized E.164 phone using a dedicated search pepper)** for exact-match lookup in the admin console (blind-index pattern).
3. **SMS cost tracking / billing pass-through?** **Log SMS count + country prefix in usage metrics (for Cloud overage/pass-through billing + anti-SMS-pumping geo/rate caps)**; self-hosters pay their own provider directly. Mandatory anti-toll-fraud rate limits per IP, phone number, and country prefix.

### `specs/features/device-flow/spec.md`
1. **MFA & token scoping for device flow?** **Enforce the user's/org's normal MFA during browser verification**, and restrict device-flow tokens to the **explicit scopes approved on the consent screen** (never allow implicit wildcard admin scopes without explicit confirmation).
2. **Configurable device code length?** **Keep `user_code` fixed at 8 chars (`XXXX-XXXX`, unambiguous uppercase consonants/digits without `0/O/1/I`)** and `device_code` at 256-bit cryptographically random entropy.
3. **Max active device codes per user?** **Yes — cap at 5 pending device codes per user** (plus strict IP rate limit on `/oauth/device/code`) to prevent table exhaustion.

### `specs/features/dynamic-registration/spec.md`
1. **Show dynamic clients in admin console?** **Yes, in the Applications list with a `"Dynamic"` badge + filter tab** so admins have full visibility and can revoke rogue dynamic clients immediately.
2. **Max dynamically registered clients per org?** **Yes — default cap of 50 per org** (configurable by platform admin) plus automatic cleanup of unused dynamic clients (e.g., no token activity for 90 days).
3. **Should `registration_access_token` expire?** **Yes — 90-day default TTL** with a rotation endpoint (`PUT /register/{client_id}` can issue a fresh token) and immediate revocation on client deletion.

### `specs/features/cloud-hosting/spec.md`
1. **AWS vs Fly.io vs Railway?** **AWS** for production Cloud Hosting (enterprise credibility, RDS Postgres, multi-region for GDPR/DPDPA, SOC 2 path).
2. **Free tier org limit vs MAU limit?** **10K MAU + 1–2 orgs on Cloud Starter** (matches `PRODUCT_SPEC.md` §5; encourages teams scaling to multiple environments/orgs to upgrade to $99/mo Pro).
3. **Shared DB+RLS vs schema-per-tenant vs DB-per-tenant?** **Shared Postgres + RLS for Starter/Pro**, with **dedicated DB/cluster option for Enterprise tier**.
4. **Self-hosted <-> Cloud migration path?** **Ship a `vaultic export` / `vaultic import` CLI bundle** (versioned JSON + encrypted password hashes + orgs/roles/apps/policies, excluding ephemeral sessions). Makes "no vendor lock-in" genuinely true in both directions.

### `specs/features/k8s/spec.md`
1. **Bitnami subcharts vs external Postgres/Redis?** **External Postgres/Redis by default in production values**, with optional disabled-by-default subcharts (`postgresql.enabled=false`, `redis.enabled=false`) for quick dev/eval clusters.
2. **Helm chart in main repo vs separate `vaultic-helm` repo?** **Keep source in main repo (`deploy/helm/vaultic`)** and publish packaged OCI charts (`oci://ghcr.io/vaultic-dev/charts/vaultic`) via GitHub Actions on release tags.
3. **Deployment vs StatefulSet?** **Deployment only.** Vaultic API and workers are stateless (all state lives in Postgres + Redis).

### `specs/features/terraform/spec.md`
1. **Go Plugin Framework vs OpenAPI codegen?** **Go using HashiCorp Terraform Plugin Framework**, optionally bootstrapping schema models from OpenAPI while hand-maintaining resource lifecycle/diff/secret-handling logic.
2. **Should `vaultic_user` be a Terraform resource?** **No for general end users (use SCIM); optionally add `vaultic_service_account` or `vaultic_bootstrap_user` only.** Managing human user lifecycles in Terraform leaks PII into `.tfstate`.
3. **Manage SCIM tokens and API keys in Terraform?** **Yes, with `Sensitive: true` and rotation triggers**, while warning in docs to use encrypted remote Terraform state.

### `specs/features/agent-identity/spec.md`
1. **RFC 8693 Token Exchange literally vs custom grant?** **Use RFC 8693 (`urn:ietf:params:oauth:grant-type:token-exchange`) with standard `act` claim** and Vaultic-specific scope attenuation rules.
2. **Max delegation chain depth?** **Start strictly at `depth = 1`** (User -> Agent; reject agent-to-sub-agent re-delegation until real demand emerges and policy semantics are proven).
3. **Show delegation tokens in user's "active sessions" view?** **Show in a separate "Authorized Agents / Delegations" tab** (not mixed into browser login sessions), with one-click revoke and clear display of agent name, granted scopes, and expiry.
4. **Token introspection for delegation tokens?** **Return full RFC 7662 introspection response preserving `sub` (the user), `act` (`{"sub": "agent_id", ...}`), `scope` (attenuated), and `client_id`** so resource servers know both who authorized the action and which agent executed it.

### `specs/features/billing-v2/spec.md`
1. **Measure MAU by login events vs token issuance?** **Measure unique human `user_id`s with any interactive auth or token refresh event in the billing window** (exclude `client_credentials` M2M tokens).
2. **HyperLogLog vs exact counts for billing?** **Use HyperLogLog for live dashboard previews**, and run an **exact `COUNT(DISTINCT user_id)` reconciliation job** at invoice time (from daily distinct-user rollups) so invoices are never approximate.
3. **Self-hosted enterprise license key: phone-home vs offline?** **Offline cryptographically signed JWT/Ed25519 license file** (encodes plan, max SSO connections, expiry date, org name). Mandatory for air-gapped fintech/govtech/defense self-hosters.
4. **Automatic vs manual downgrade during dunning?** **Grace period (14 days with escalating email warnings + admin banner), then automatically restrict *creating new* paid resources (e.g., new SSO connections) — NEVER break existing user logins or lock customers out of active SSO** during dunning. Escalate prolonged non-payment to manual review.
