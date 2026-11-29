---
paths:
  - "backend/app/routers/auth*.py"
  - "backend/app/routers/oauth*.py"
  - "backend/app/routers/oidc*.py"
  - "backend/app/routers/saml*.py"
  - "backend/app/services/auth*.py"
  - "backend/app/services/token*.py"
  - "backend/app/services/oauth*.py"
  - "backend/app/services/oidc*.py"
  - "backend/app/services/saml*.py"
  - "backend/app/services/mfa*.py"
  - "backend/app/services/session*.py"
  - "backend/app/templates/**"
  - "backend/app/utils/jwt*.py"
  - "backend/app/utils/crypto*.py"
  - "backend/app/utils/token*.py"
---

# Identity protocol rules

- OIDC Authorization Code + PKCE is the primary flow. PKCE mandatory for public clients.
- JWTs: RS256 only, auto-rotated signing keys, `kid` in header, claims per OIDC Core.
- Refresh tokens rotate on every use; old token immediately invalidated.
- Delegation tokens (RFC 8693): `act` claim, 3-way scope intersection, non-refreshable, max 8h.
- Redirect URI validation: exact match against registered URIs. No wildcards. No open redirects.
- State and nonce parameters: required and validated.
- Password hashing: bcrypt cost 12. All tokens/codes from CSPRNG.
- Constant-time comparison for all secret comparisons.
- Hosted auth pages (Jinja2): `html.escape()` for all dynamic values, CSRF on all forms, CSP headers.
- SAML: use pysaml2 for all XML operations. Never construct or parse SAML manually.
- Never log tokens, passwords, signing keys, client secrets, or authorization codes.
- Generic error messages only. Never expose internal state to users.
- Rate-limit: login, token endpoint, MFA verify, password reset, signup.
