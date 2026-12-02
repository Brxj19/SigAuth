# Vaultic Tier 0–3 Design Prototype

Interactive, zero-build HTML/CSS/JS design system, hosted authentication pages, and admin console prototype for **Vaultic** — modeled on RevForge's production-grade dark-first design discipline and aligned to `specs/features/hosted-pages/spec.md`, `specs/features/oidc-compliance/spec.md`, `specs/features/saml/spec.md`, `specs/features/org-branding/spec.md`, and `specs/features/agent-identity/spec.md`.

## Open the prototype

Open `artifacts/index.html` directly in any modern browser (works over `file://` with no build step), or serve locally:

```bash
python3 -m http.server 4173 --directory artifacts
# then open http://localhost:4173
```

## File layout

| File | Purpose |
|---|---|
| `index.html` | Prototype shell (sidebar navigation, clean top bar, and main stage) |
| `styles/tokens.css` | Dark-first CSS variables (`#000` canvas, Vaultic Emerald default accent, AI agent purple, per-org accent presets, light-theme override, IBM Plex Sans + Mono, spacing, radii, easing curves) |
| `styles/primitives.css` | Shared UI primitives for both Hosted Auth Pages and Admin Console (buttons, inputs, 6-cell OTP, password strength meter, pills, callouts, cards, tables, copy lines, toasts) |
| `styles/hosted-auth.css` | Hosted auth page layout & components designed to port directly into `backend/app/templates/` (Jinja2 SSR, strict CSP, zero Lottie CDN, responsive down to `320px`) |
| `styles/admin.css` | Admin console & Agent Identity harness layouts (KPI grids, sparklines, bar charts, sticky detail inspectors, permission matrices, branding live preview, modals) |
| `js/prototype.js` | Hash router, Design System UI Kit, Spec Map, and all 7 Hosted Auth flows |
| `js/admin.js` | All 8 Admin Console & AI Agent Identity screens (`window.VaulticAdmin`) |

## Deliverable 1 — Foundation & Hosted Auth Pages (7 screens)

- **UI Kit & Tokens (`#/ui`)** — Color swatches, contrast-verified typography, buttons, inputs, live 6-digit OTP widget, live password strength meter, pills, callouts, copy lines, and toasts.
- **Screens & API Map (`#/map`)** — Full screen-to-spec-to-endpoint contract across all 15 built screens.
- **Hosted Login (`#/hosted/login`)** — Default (email/password + Google/GitHub/Microsoft + Passkey), Invalid credentials (`role="alert"` generic anti-enumeration error), Account lockout (live countdown timer), Slow loading (`>3s` "Still working…" message per `HP-04`), and Enterprise SAML 2.0 SSO org mode.
- **Hosted Signup & Email Verification (`#/hosted/signup`)** — Registration form with live 4-criteria password strength meter + HIBP k-anonymity indicator, advancing to 6-digit email verification with resend cooldown timer.
- **Hosted MFA Challenge & Setup (`#/hosted/mfa`)** — TOTP 6-digit OTP input (`inputmode="numeric"`, `autocomplete="one-time-code"`), WebAuthn/Passkey biometric prompt, Backup recovery code entry, and First-time MFA setup (scalable inline SVG QR + copyable manual secret + 8 backup recovery codes grid).
- **Hosted Consent & AI Agent Delegation (`#/hosted/consent`)** — Standard OAuth 2.1 app consent (`HP-06`) AND RFC 8693 AI Agent Delegation consent (`AGENT-03`) with `sub` → `act` chain, attenuated scope selection, non-refreshable TTL picker (`15m` / `1h` / `4h` / `8h max`), and live JWT claims inspector.
- **Hosted Password Reset (`#/hosted/reset`)** — Complete 4-step flow (Request → Check inbox → New password with session-revocation warning → Complete).
- **Session Expired & Transitions (`#/hosted/expired`)** — Session expired preserving return URL, Pure-CSS redirect interstitial (`HP-07` zero Lottie CDN), and Signed-out confirmation (`__Host-vaultic_sso` cleared).
- **Hosted Auth Error Page (`#/hosted/error`)** — `login_error_page` with switchable generic OIDC error states (`invalid_redirect_uri`, `access_denied`, `invalid_client`, `server_error`) and copyable correlation `request_id`.

## Deliverable 2 — Admin Console & Agent Identity Harness (8 screens)

- **Dashboard (`#/admin/dashboard`)** — MAU, active users, registered apps, active RFC 8693 delegations, 14-day human vs agent issuance bar chart, JWKS/SAML/audit security posture, and recent audit feed.
- **Users (`#/admin/users`)** — Search + status filter (`Active`, `Locked`, `Unverified`, `Inactive`), sticky detail inspector with group badges, active browser sessions (revoke), authorized AI agents (revoke), lock/unlock, MFA reset, and revoke-all.
- **Applications & OIDC (`#/admin/apps`)** — `web`/`spa`/`m2m`/`agent` apps, discovery & JWKS URLs with active/grace RS256 `kid`, client secret show-once rotation, redirect URI allowlist, and PKCE / first-party / explicit-role-mapping toggles.
- **Roles & Groups (`#/admin/roles`)** — Semantic role hierarchy permission matrix (`viewer` → `member` → `manager` → `admin` → `platform_admin` + explicit deny rules) and Groups & per-app assignments view.
- **SAML Connections (`#/admin/saml`)** — `ee/` commercial federation (Okta, Entra ID), dedicated X.509 cert expiry countdown, SP Entity ID & ACS copy lines, SSO enforcement & JIT toggles, and pysaml2 handshake test.
- **Branding (`#/admin/branding`)** — Live interactive hosted-login preview responding in real time to org display name, custom issuer domain, accent preset, dark/light/auto theme policy, and "Secured by Vaultic" footer toggle.
- **Audit Log (`#/admin/audit`)** — Partitioned immutable audit viewer with **Human vs AI Agent** (`actor_type=agent`) filtering (`AGENT-05`), structured JSON payload inspector (`sub`, `agent_id`, `delegation_token_jti`), and CSV/SIEM export.
- **Agent Identity (`#/admin/agents`)** — Full `AGENT-01`–`07` harness: Active Delegation Tokens table (`sub` → `act`, attenuated scopes, TTL/rate-limit cap, single & org-wide revoke), Registered Agents registry + interactive "Register agent" modal, and live **RFC 7662 Token Introspection** + Python SDK inspector.
