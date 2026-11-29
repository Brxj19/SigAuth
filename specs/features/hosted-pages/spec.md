# Feature: Hosted Auth Page Polish

**Status:** Draft
**Priority:** P0 (Tier 0 — fix before launch)
**Depends on:** Rebrand (REB-04), Security hardening (SEC-01 CSRF, SEC-02 headers)

## Overview

Vaultic's hosted auth pages (login, MFA, consent, logout) are the user-facing entry point for every application that uses Vaultic. They are currently rendered as inline HTML strings in `auth_page_renderer.py` (461 lines of Python string concatenation with embedded CSS). The pages have a polished visual design but lack accessibility, proper responsive behavior below 900px, i18n support, and themability. This spec defines the requirements for production-ready hosted pages.

---

## Current State

### Pages that exist (6 total)
| Function | Path | Purpose |
|---|---|---|
| `render_authorize_login_page` | `GET /authorize/login-page` | Email + password login form |
| `render_authorize_mfa_page` | `POST /authorize/submit` (when MFA needed) | TOTP code entry + setup (QR code) |
| `render_authorize_backup_codes_page` | `POST /authorize/mfa-submit` (after MFA setup) | Display backup codes before redirect |
| `render_authorize_transition_page` | `POST /authorize/submit` or `mfa-submit` (success) | "Redirecting you to {app}" interstitial |
| `render_logged_out_page` | `GET /logout` | "You've been signed out" confirmation |
| `login_error_page` | Various error states | Generic error with retry link |

### What's good
- Clean, modern visual design (monochrome, Manrope font, rounded cards)
- Uses `html.escape()` for XSS prevention in dynamic values ✓
- Loads Lottie animation via external CDN for transition pages
- Has one responsive breakpoint at 900px (grid → single column)
- Cookie settings are correct (HttpOnly, Secure, SameSite=Lax) ✓

### What's wrong
- See requirements below.

---

## Requirements

### HP-01: Template Engine (HIGH)

- The system MUST replace Python string concatenation with a proper template engine (Jinja2).
- Templates MUST be stored as `.html` files in `backend/app/templates/`, not as Python strings.
- Shared layout (head, styles, footer) MUST be in a `base.html` template that individual pages extend.
- This unblocks per-org theming (Tier 1) — Jinja2 can inject org-specific CSS variables.

### HP-02: Accessibility (HIGH)

The current pages have zero ARIA attributes, no semantic HTML, no focus management.

- All form inputs MUST have associated `<label>` elements (not just visual labels).
- The login form MUST have `role="main"` on the primary content area.
- Error messages MUST use `role="alert"` and `aria-live="assertive"` so screen readers announce them.
- The MFA code input MUST have `inputmode="numeric"` and `autocomplete="one-time-code"`.
- All interactive elements MUST be keyboard-navigable (tab order, Enter to submit).
- Color contrast MUST meet WCAG 2.1 AA (4.5:1 for normal text, 3:1 for large text). The current gray-on-white text (#6b7280 on #ffffff) is 4.6:1 — barely passing. Verify all combinations.
- Focus states MUST be visible (the current `box-shadow` focus ring is good, verify it's on all inputs).
- Pages MUST have a `<title>` that includes the action (e.g., "Sign in — Vaultic", "Verify your identity — Vaultic").

### HP-03: Responsive Design (MEDIUM)

The current responsive breakpoint at 900px collapses the two-column grid to single column. Additional work needed:

- Pages MUST be usable on screens as narrow as 320px (iPhone SE).
- The login form MUST NOT require horizontal scrolling on mobile.
- Input fields and buttons MUST be large enough for touch targets (minimum 44x44px per WCAG 2.5.5).
- The QR code on the MFA setup page MUST scale down on mobile without cropping.
- The Lottie animation on transition pages SHOULD be hidden on screens below 600px (save bandwidth).

### HP-04: Loading and Error States (MEDIUM)

- The login form MUST show a loading state (button disabled, spinner) while the form is submitting. Currently the form submits as a standard POST with full page reload — there's no indication of progress.
- If the form submission takes longer than 3 seconds, a "Still working..." message SHOULD appear.
- Error messages MUST persist until the user interacts with the form again (not auto-dismiss).
- Network errors (form submission fails entirely) MUST show a user-friendly message, not a browser error page.

### HP-05: Security Hardening (from SEC spec) (HIGH)

- All forms MUST include a CSRF token (per SEC-01).
- Pages MUST set `Content-Security-Policy` that restricts script sources (per SEC-02). The Lottie CDN dependency (`unpkg.com`) MUST either be:
  - Self-hosted (copy the script into the Vaultic static assets), or
  - Explicitly allowed in CSP with a specific hash or integrity attribute
- Pages MUST NOT load any external resources that aren't explicitly whitelisted in CSP.

### HP-06: Page Not Yet Built — Consent Screen (HIGH)

Per OIDC-02, a consent page is needed. This is a new page, not a polish of an existing one.

- The consent page MUST show: application name, application logo, requested scopes with descriptions, "Allow" and "Deny" buttons.
- The consent page MUST use the same template system and styling as the login page.
- The consent page MUST be accessible (same requirements as HP-02).

### HP-07: External Dependency Reduction (LOW)

- The Lottie animation loads from `unpkg.com` (CDN). This creates:
  - A privacy concern (unpkg logs request IPs)
  - A CSP complication (must allow external script)
  - A reliability concern (CDN outage breaks the transition page)
- The system SHOULD self-host the Lottie player script and animation file.
- Alternatively, the transition page MAY use a simple CSS animation instead of Lottie.

### HP-08: i18n Readiness (LOW)

- The system SHOULD NOT hardcode English strings directly in templates. All user-facing text SHOULD be in a translations dictionary that templates reference.
- Full i18n (multiple languages) is Tier 2+. For now, the goal is to have all strings in one place so translation is possible later.
- Error messages from the API SHOULD use error codes that the frontend translates, not pre-formatted English strings.

---

## Out of Scope

- Per-org branding / theming — Tier 1 (`features/org-branding/`)
- Custom email templates — Tier 1 (`features/email-templates/`)
- Social login buttons on the login page — Tier 1 (`features/social-login/`)
- Account chooser UI — Tier 1+ (requires `prompt=select_account`)
- Password reset flow as hosted pages — currently API-only, hosted page version is Tier 1

---

## Decisions (resolved)

- [x] **SSR vs SPA:** Jinja2 SSR + minimal vanilla JS (only for WebAuthn/Passkeys, password strength meter, copy buttons). Zero framework bundle, strict CSP compliance, fastest TTFB.
- [x] **Replace Lottie with CSS:** Yes, replace completely with pure CSS animations/SVG. Drops ~100KB and removes the third-party JS CDN dependency.
- [x] **Dark mode:** Yes — support `prefers-color-scheme` via CSS variables, with an org-branding override (`auto` | `light` | `dark`) so orgs with a specific brand palette don't clash.
