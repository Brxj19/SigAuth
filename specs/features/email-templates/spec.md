# Feature: Email Templates

**Status:** Draft
**Priority:** P1 (Tier 1 — market entry)
**Depends on:** Org branding (BRAND-01, BRAND-06), Observability (OBS-01 logging)

## Overview

Vaultic sends transactional emails for critical auth flows: password reset, email verification, welcome, MFA setup, account lockout, and org invitations. The current implementation is 138 lines of Python string concatenation with inline HTML. This needs to become a proper template system with consistent design, org branding, i18n readiness, and deliverability best practices.

This is not about marketing emails or newsletters. These are purely transactional, triggered by user actions.

---

## Requirements

### EMAIL-01: Template Engine (HIGH)

- The system MUST use Jinja2 for email templates (same engine as hosted pages).
- Templates MUST be stored as files in `backend/app/templates/emails/`.
- Each email MUST have both an HTML template and a plain-text fallback (multipart/alternative).
- The system MUST NOT use string concatenation for email body construction.

### EMAIL-02: Base Layout (HIGH)

- All emails MUST share a base layout template (`_base.html`) that includes:
  - Responsive HTML email boilerplate (table-based layout for Gmail/Outlook compatibility)
  - Header with org logo (or Vaultic logo if no branding)
  - Footer with: org name, support link (if set), unsubscribe link (for notification emails), "Powered by Vaultic"
  - Inline CSS (email clients strip `<style>` tags — all styles MUST be inline)
- The layout MUST render correctly in: Gmail (web + mobile), Outlook (2016+), Apple Mail, Yahoo Mail.
- Maximum email width: 600px (email best practice).

### EMAIL-03: Email Types (HIGH)

| Email | Trigger | Key content |
|---|---|---|
| `welcome` | User created (non-SSO) | Welcome message, verify email link |
| `email_verification` | Email verification requested | Verification link (expires 24h) |
| `password_reset` | Password reset requested | Reset link (expires 1h) |
| `password_changed` | Password successfully changed | Notification (no action needed) |
| `mfa_enabled` | MFA turned on | Confirmation + recovery info |
| `account_locked` | Too many failed login attempts | Unlock instructions, lockout duration |
| `org_invitation` | Admin invites a user to an org | Accept invitation link |
| `login_from_new_device` | Login from unrecognized device/IP | Device info, "not you?" link |

- Each email MUST include a clear call-to-action button styled with the org's `primary_color`.
- Action links MUST include an HMAC token for verification (not just a UUID — prevents enumeration).

### EMAIL-04: Branding Integration (HIGH)

- Templates MUST accept branding context variables:
  - `branding.logo_url` — header logo
  - `branding.primary_color` — CTA button color
  - `branding.org_name` — used in subject line and body
  - `branding.support_url` — footer support link
- When no org branding is configured, emails MUST use Vaultic defaults.
- The "From" name MUST be `{org_name} via Vaultic` (or just `Vaultic` if no org name).

### EMAIL-05: Delivery (MEDIUM)

- The system MUST send emails via configurable SMTP (default) or an HTTP API provider.
- SMTP configuration via settings: `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_USE_TLS`.
- The system SHOULD support pluggable providers (SendGrid, AWS SES, Mailgun) via a provider interface:
  ```python
  class EmailProvider(ABC):
      async def send(self, to: str, subject: str, html: str, text: str) -> None: ...
  ```
- Email sending MUST be async (don't block the HTTP response).
- Failed sends MUST be logged with the error (but NOT the email content — it may contain tokens).

### EMAIL-06: Rate Limiting (MEDIUM)

- The system MUST rate-limit emails per recipient:
  - Password reset: 3 per hour per email address
  - Email verification: 3 per hour per email address
  - All transactional: 20 per hour per email address
- Rate limiting MUST use Redis counters (same pattern as API rate limiting).
- Exceeding the limit MUST NOT return an error to the user (to prevent enumeration). The email is silently dropped and logged.

### EMAIL-07: i18n Readiness (LOW)

- Templates MUST separate content strings into a locale file (e.g., `emails/locales/en.json`).
- The template renders with `{{ t('welcome.subject') }}` (or Jinja2 equivalent).
- Tier 1 ships English only. The structure MUST support adding locales later without changing templates.
- The email locale is determined by: user preference (if set) → org default locale → English.

### EMAIL-08: Testing (LOW)

- The admin console MUST provide a "Send test email" button for each template.
- Test emails MUST be sent to the admin's own email address with `[TEST]` prefix in the subject.
- In development, the system SHOULD support MailHog/MailPit as the SMTP target (already standard in Docker dev stacks).

---

## Out of Scope

- Marketing emails or newsletters — not an identity platform concern
- Email analytics (open tracking, click tracking) — privacy concern, not planned
- Custom email templates per org (orgs write their own HTML) — Tier 3
- Attachment support — not needed for auth emails
- Email queueing with persistent retry (Celery/ARQ) — Tier 2; async fire-and-forget is sufficient for Tier 1

---

## Decisions (resolved)

- [x] **"Powered by Vaultic" footer:** Removable on Pro/Enterprise Cloud (and configurable in self-hosted OSS so self-hosters aren't alienated).
- [x] **Template configurability:** File-based defaults + DB-backed per-org overrides via API for safe fields (subject, intro text, CTA label, footer). No arbitrary Jinja2 from user input (SSTI risk) — use strict sandboxed variable substitution (`{{user_name}}`, `{{action_url}}`).
- [x] **Local dev email:** MailPit. Actively maintained, faster, cleaner REST API for automated E2E email-token tests, drop-in SMTP compatible.
