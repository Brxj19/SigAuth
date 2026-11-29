# Scenarios: Hosted Auth Page Polish

## HP-01: Template engine

### Scenario: Login page renders from Jinja2 template
**Given** the template `templates/auth/login.html` exists
**When** `/authorize/login-page` is requested
**Then** the page is rendered by Jinja2, not Python string concatenation
**And** the product name, tagline, and app details are injected as template variables

---

## HP-02: Accessibility

### Scenario: Login form is screen-reader accessible
**Given** a screen reader user visits the login page
**When** they navigate the form
**Then** every input has an associated label announced by the screen reader
**And** errors are announced via `aria-live="assertive"`

### Scenario: MFA input has correct input mode
**Given** a user is on the MFA verification page
**When** they focus the code input on a mobile device
**Then** a numeric keyboard appears (via `inputmode="numeric"`)

### Scenario: Keyboard navigation works
**Given** a user is on the login page
**When** they press Tab
**Then** focus moves through: email → password → submit button in order
**And** pressing Enter on the submit button submits the form

### Scenario: Color contrast meets WCAG AA
**Given** the login page is rendered
**When** color contrast is measured for all text elements
**Then** every text/background combination has a contrast ratio ≥ 4.5:1

---

## HP-03: Responsive design

### Scenario: Login page on 320px screen
**Given** the viewport is 320px wide
**When** the login page renders
**Then** no horizontal scrollbar appears
**And** all form elements are fully visible and usable
**And** touch targets are ≥ 44x44px

### Scenario: QR code scales on mobile
**Given** the viewport is 375px wide (iPhone)
**When** the MFA setup page renders with a QR code
**Then** the QR code is fully visible without horizontal scroll
**And** the QR code is still scannable by an authenticator app

---

## HP-04: Loading states

### Scenario: Form shows loading state on submit
**Given** a user fills in the login form and clicks "Sign in"
**When** the form is submitting
**Then** the button shows a loading spinner
**And** the button is disabled (no double-submit)

---

## HP-05: Security

### Scenario: CSRF token present in login form
**Given** a user visits the login page
**When** the HTML source is inspected
**Then** the form contains a hidden `csrf_token` field
**And** a `__Host-csrf` cookie is set

### Scenario: No external scripts loaded without CSP allowance
**Given** the login page is rendered
**When** the `Content-Security-Policy` header is checked
**Then** every `<script>` tag's source is allowed by the CSP
**And** no inline scripts exist (or they have CSP nonces)

---

## HP-06: Consent page

### Scenario: Consent screen displays scopes
**Given** an app requests `openid profile email` scopes
**When** the consent page is shown
**Then** three scope items are displayed with human-readable descriptions
**And** the app name and logo are shown
**And** "Allow" and "Deny" buttons are visible

### Scenario: Consent screen deny redirects correctly
**Given** a user is on the consent screen
**When** they click "Deny"
**Then** they are redirected to the app's `redirect_uri` with `error=access_denied&state={original_state}`
