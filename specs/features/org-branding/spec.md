# Feature: Organization Branding

**Status:** Draft
**Priority:** P1 (Tier 1 — market entry)
**Depends on:** Hosted pages (HP-01 Jinja2 template engine), Data model rework

## Overview

Every B2B SaaS customer wants their login page to look like THEIR product, not like Vaultic. When a user of Acme Corp's SaaS tool logs in, they should see Acme's logo, Acme's colors, and Acme's name — not Vaultic's. This is table-stakes for any identity platform.

Organization branding lets each org customize the hosted login, signup, MFA, consent, and password-reset pages served by Vaultic. The branding is per-org, so each of Vaultic's customers can have their own look.

---

## Requirements

### BRAND-01: Branding Settings (HIGH)

Each organization MUST be able to configure:

| Setting | Type | Default |
|---|---|---|
| `logo_url` | URL to logo image (PNG/SVG, max 2MB) | Vaultic logo |
| `primary_color` | Hex color (e.g., `#2563EB`) | Vaultic blue |
| `background_color` | Hex color | `#FFFFFF` |
| `button_text_color` | Hex color | `#FFFFFF` |
| `font_family` | Google Fonts name or system font | `Inter` |
| `page_title` | Text shown in browser tab | Org name |
| `support_url` | Link to org's support page | Hidden if unset |
| `privacy_url` | Link to org's privacy policy | Hidden if unset |
| `terms_url` | Link to org's terms of service | Hidden if unset |

- Settings MUST be stored in a new `org_branding` table (1:1 with orgs).
- All settings MUST be optional. Missing settings fall back to Vaultic defaults.

### BRAND-02: Logo Upload (HIGH)

- Org admins MUST be able to upload a logo via the admin console.
- Accepted formats: PNG, SVG, JPEG, WebP.
- Maximum file size: 2 MB.
- The system MUST validate the file is actually an image (check magic bytes, not just extension).
- Logos MUST be served from Vaultic's own domain (not stored as external URLs to avoid mixed-content and tracking issues).
- Storage: local filesystem in development, S3-compatible object store in production (configurable via `STORAGE_BACKEND` setting).

### BRAND-03: Hosted Page Rendering (HIGH)

- The Jinja2 template engine (HP-01) MUST accept branding variables in the template context:
  - `branding.logo_url`, `branding.primary_color`, `branding.background_color`, etc.
- Templates MUST use CSS custom properties driven by branding values:
  ```css
  :root {
    --brand-primary: {{ branding.primary_color }};
    --brand-bg: {{ branding.background_color }};
    --brand-btn-text: {{ branding.button_text_color }};
  }
  ```
- When no org branding is set, pages MUST render with Vaultic defaults.
- Branding MUST be loaded once per auth flow (at the `/authorize` redirect), not on every page load.

### BRAND-04: Branding API (MEDIUM)

- `GET /api/v1/admin/orgs/{org_id}/branding` — returns current branding settings.
- `PUT /api/v1/admin/orgs/{org_id}/branding` — updates branding settings (org admin only).
- `POST /api/v1/admin/orgs/{org_id}/branding/logo` — uploads a logo (multipart form, org admin only).
- `DELETE /api/v1/admin/orgs/{org_id}/branding/logo` — removes the logo (reverts to Vaultic default).
- `GET /api/v1/branding/{org_id}/logo` — public endpoint to serve the logo (used by hosted pages).

### BRAND-05: Branding Preview (MEDIUM)

- The admin console MUST show a live preview of the login page with the current branding settings.
- Changes MUST be previewable before saving.
- The preview MUST render on both desktop and mobile viewports.

### BRAND-06: Email Branding (MEDIUM)

- Branding settings MUST also apply to transactional emails (password reset, welcome, MFA setup):
  - Logo in the email header
  - Primary color for buttons
  - Org name in the from name and subject line
- Email branding uses the same `org_branding` settings — no separate config.

### BRAND-07: Branding Caching (LOW)

- Branding settings MUST be cached in Redis (key: `branding:{org_id}`, TTL: 5 minutes).
- Cache MUST be invalidated on branding update.
- Logo files MUST be served with `Cache-Control: public, max-age=86400` (1 day).

---

## Out of Scope

- Custom CSS injection (too much surface area for XSS) — Tier 3
- Custom HTML templates (orgs write their own login page) — Tier 3
- Custom domain per org (login.acme.com instead of auth.vaultic.com/org/acme) — Tier 2
- Favicon per org — Tier 2
- Dark mode toggle per org — Tier 2

---

## Decisions (resolved)

- [x] **Per-org vs per-app:** Per-org in Tier 1, with optional per-app override fields (`logo_url`, `primary_color`) added in Tier 2+ if needed (inherit from org when NULL).
- [x] **Logo storage:** Storage abstraction interface (`StorageBackend`) with local filesystem default for self-hosted (strictly validated raster PNG/WebP/JPEG — never serve raw SVG to avoid XSS) and S3/R2 driver for cloud/HA.
- [x] **Branding API access:** Writes under `/api/v1/orgs/{org}/branding` (admin-authenticated); public read endpoint (`GET /api/v1/public/orgs/{slug}/branding` or embedded in SSR hosted pages) returning only non-sensitive visual fields.
