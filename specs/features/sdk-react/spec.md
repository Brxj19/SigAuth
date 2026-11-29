# Feature: React SDK (@vaultic/react)

**Status:** Draft
**Priority:** P2 (Tier 2 — enterprise ready)
**Depends on:** JavaScript SDK (Tier 1, `@vaultic/sdk`)

## Overview

The React SDK was introduced as a basic hook package in Tier 1 (SDK-JS-06). Tier 2 expands it into a full-featured React integration with advanced patterns: server components (Next.js App Router), route guards with role-based access, organization switching, and pre-built UI components.

This is a separate spec because Tier 2 React features go beyond "wrap the core SDK in hooks" into React-specific patterns and components.

**Package:** `@vaultic/react` (npm, expanded from Tier 1)

---

## Requirements

### REACT-01: Next.js App Router Support (HIGH)

- The SDK MUST support Next.js 14+ App Router (Server Components + Client Components).
- Server-side token validation in middleware:

```typescript
// middleware.ts
import { withVaulticAuth } from '@vaultic/react/next';

export default withVaulticAuth({
  issuer: 'https://auth.example.com',
  loginUrl: '/login',
  publicPaths: ['/about', '/pricing'],
});
```

- Server Component helpers:

```typescript
// app/dashboard/page.tsx (Server Component)
import { getSession } from '@vaultic/react/next';

export default async function Dashboard() {
  const session = await getSession();
  return <h1>Hello {session.user.name}</h1>;
}
```

- The SDK MUST handle token refresh in the Next.js middleware (not client-side).

### REACT-02: Role-Based Route Guards (HIGH)

```tsx
<ProtectedRoute requiredRoles={["admin"]}>
  <AdminDashboard />
</ProtectedRoute>

<ProtectedRoute requiredPermissions={["billing:read"]}>
  <BillingPage />
</ProtectedRoute>
```

- `requiredRoles` — user must have at least one of the listed roles.
- `requiredPermissions` — user must have all listed permissions.
- When unauthorized, the component renders a configurable fallback (default: redirect to a "not authorized" page).
- Role and permission checks use the access token claims (no server call needed).

### REACT-03: Organization Switcher (MEDIUM)

- The SDK MUST provide an `<OrgSwitcher>` component for multi-org users.
- Component behavior:
  - Fetches the user's organizations from the API
  - Displays a dropdown/modal with org names and logos
  - Switching orgs re-authenticates with the new org's context (triggers a new OIDC flow with `org_id` hint)
- `useOrganization()` hook returns the current org context.

### REACT-04: User Profile Components (MEDIUM)

Pre-built, unstyled (headless) components:

- `<UserButton>` — avatar + dropdown with name, email, org, and logout
- `<UserProfile>` — full profile page with editable fields (name, email, avatar)
- `<MFASetup>` — MFA enrollment flow (TOTP QR code, verification)
- `<PasskeyManager>` — list, rename, delete passkeys

All components MUST be:
- Headless (render props or slot pattern) — customers bring their own styling
- Accessible (ARIA labels, keyboard navigation)
- Composable (use individually, not as an all-or-nothing suite)

### REACT-05: Loading and Error States (MEDIUM)

- `useVaultic()` MUST expose: `isLoading` (initial auth check), `error` (auth failure details).
- `<VaulticProvider>` MUST accept `loadingComponent` and `errorComponent` props.
- Authentication state transitions MUST be smooth (no flash of unauthenticated content).
- The SDK MUST support React Suspense boundaries.

### REACT-06: Token Attachment (LOW)

- `useAccessToken()` — returns a function that gets a fresh access token (auto-refreshing).
- `<VaulticProvider>` MUST accept an `onAccessToken` callback for attaching tokens to API clients:

```tsx
<VaulticProvider
  onAccessToken={(token) => {
    axios.defaults.headers.common['Authorization'] = `Bearer ${token}`;
  }}
>
```

- The SDK SHOULD provide a pre-built Axios interceptor and fetch wrapper.

---

## Out of Scope

- Vue / Angular / Svelte equivalents — separate packages in Tier 3
- Pre-styled components (Tailwind, MUI, etc.) — Tier 3
- React Native — separate package, Tier 3
- Invitation flow components — Tier 3

---

## Decisions (resolved)

- [x] **Component pattern:** Hooks (`useVaultic`, `useUser`, `useOrg`, `usePermissions`) + compound components (`<OrgSwitcher.Root>`, `<OrgSwitcher.Trigger>`, etc., matching Radix/Kobalte idioms).
- [x] **Next.js packaging:** Start as `@vaultic/react/next` subpath export (keeps versioning synchronized); split into `@vaultic/next` only if server/middleware adapters diverge significantly.
- [x] **Org switcher flow:** Background token exchange (refresh token with target `org_id` parameter) when switching within an active session, falling back to full OIDC redirect only if the target org requires step-up auth (MFA or SAML SSO).
