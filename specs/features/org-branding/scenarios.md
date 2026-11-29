# Scenarios: Organization Branding

## BRAND-01: Branding Settings

### Scenario: Org admin sets branding
**Given** an org admin for "Acme Corp"
**When** they set `logo_url`, `primary_color = "#FF5733"`, and `page_title = "Acme Login"`
**Then** the `org_branding` record is created/updated for Acme's org
**And** the Redis cache `branding:{org_id}` is invalidated

### Scenario: Missing settings fall back to Vaultic defaults
**Given** Acme Corp has set only `primary_color`
**When** the login page renders
**Then** the logo is Vaultic's default logo
**And** the button color is `#FF5733` (Acme's color)
**And** the background is `#FFFFFF` (Vaultic default)

---

## BRAND-02: Logo Upload

### Scenario: Upload a valid PNG logo
**Given** an org admin
**When** they upload a 150KB PNG file via `POST /api/v1/admin/orgs/{org_id}/branding/logo`
**Then** the file is stored and served from `/api/v1/branding/{org_id}/logo`
**And** `org_branding.logo_url` points to the served path

### Scenario: Reject oversized logo
**Given** an org admin
**When** they upload a 5MB PNG file
**Then** the system rejects with "Logo must be under 2MB"

### Scenario: Reject non-image file
**Given** an org admin
**When** they upload a `.exe` file renamed to `.png`
**Then** the system validates magic bytes, detects it's not an image
**And** rejects with "Invalid image format"

---

## BRAND-03: Hosted Page Rendering

### Scenario: Login page shows org branding
**Given** Acme Corp has branding configured with a custom logo and blue primary color
**When** a user of Acme's SaaS app is redirected to Vaultic's login page
**Then** the page shows Acme's logo in the header
**And** the "Sign in" button is blue
**And** the browser tab title is "Acme Login"

### Scenario: Unbranded org shows Vaultic defaults
**Given** an org with no branding configured
**When** a user reaches the login page
**Then** the Vaultic logo is shown
**And** Vaultic's default colors are used

---

## BRAND-06: Email Branding

### Scenario: Password reset email uses org branding
**Given** Acme Corp has branding with a logo and `primary_color = "#FF5733"`
**When** a user in Acme's org requests a password reset
**Then** the email header shows Acme's logo
**And** the "Reset Password" button is `#FF5733`
**And** the from name is "Acme Corp via Vaultic"

---

## BRAND-07: Caching

### Scenario: Branding is served from cache
**Given** Acme's branding was loaded 2 minutes ago
**When** another user in Acme's org loads the login page
**Then** the branding is read from Redis (no database query)

### Scenario: Cache is invalidated on update
**Given** Acme's branding is cached
**When** the admin updates the primary color
**Then** the Redis key `branding:{org_id}` is deleted
**And** the next page load fetches fresh branding from the database
