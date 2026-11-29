# Scenarios: React SDK (@vaultic/react)

## REACT-01: Next.js App Router

### Scenario: Middleware protects server routes
**Given** a Next.js app with `withVaulticAuth` middleware
**When** an unauthenticated user visits `/dashboard`
**Then** they are redirected to `/login` with a `returnTo` parameter

### Scenario: Server Component accesses session
**Given** a Next.js Server Component calling `getSession()`
**When** a valid session cookie exists
**Then** the component receives `{ user: { sub, email, name, roles } }`
**And** no client-side JavaScript is needed for the initial render

### Scenario: Public paths bypass auth
**Given** `publicPaths: ['/about', '/pricing']` in the middleware config
**When** an unauthenticated user visits `/about`
**Then** the page renders without redirection

---

## REACT-02: Role-Based Route Guards

### Scenario: Admin-only route allows admin
**Given** `<ProtectedRoute requiredRoles={["admin"]}>` wrapping `<AdminDashboard>`
**And** the user has role `admin`
**When** the route renders
**Then** `<AdminDashboard>` is shown

### Scenario: Admin-only route blocks non-admin
**Given** `<ProtectedRoute requiredRoles={["admin"]}>` wrapping `<AdminDashboard>`
**And** the user has role `member`
**When** the route renders
**Then** the fallback "Not authorized" page is shown

### Scenario: Permission-based guard checks all permissions
**Given** `<ProtectedRoute requiredPermissions={["billing:read", "billing:write"]}>`
**And** the user has permissions `["billing:read"]` (missing `billing:write`)
**When** the route renders
**Then** the fallback is shown (must have ALL listed permissions)

---

## REACT-03: Organization Switcher

### Scenario: Multi-org user switches org
**Given** a user who belongs to org "Acme" and org "Globex"
**And** they are currently in "Acme"
**When** they open `<OrgSwitcher>` and select "Globex"
**Then** a new OIDC authorization is triggered with org_id hint for Globex
**And** the user is authenticated in the Globex context
**And** `useOrganization()` returns Globex data

### Scenario: Single-org user sees no switcher
**Given** a user who belongs to only 1 org
**When** `<OrgSwitcher>` renders
**Then** the switcher is hidden (or shows the single org with no dropdown)

---

## REACT-04: User Profile Components

### Scenario: UserButton renders avatar and dropdown
**Given** an authenticated user with name "Alice Smith"
**When** `<UserButton>` renders
**Then** it shows an avatar (initials "AS" or profile image)
**And** clicking it opens a dropdown with name, email, and logout button

### Scenario: PasskeyManager lists registered passkeys
**Given** a user with 2 passkeys (laptop, phone)
**When** `<PasskeyManager>` renders
**Then** it shows 2 entries with device names, last used dates
**And** each entry has "Rename" and "Delete" actions

---

## REACT-05: Loading States

### Scenario: No flash of unauthenticated content
**Given** a React app with `<VaulticProvider>`
**When** the page loads and the auth check is in progress
**Then** `isLoading = true` and `loadingComponent` is rendered
**And** the protected content is NOT briefly visible

### Scenario: Suspense integration
**Given** a Suspense boundary around `<ProtectedRoute>`
**When** the auth state is resolving
**Then** the Suspense fallback is shown (not a blank screen)
