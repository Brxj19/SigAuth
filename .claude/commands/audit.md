---
description: Read-only bug and security audit of a Vaultic area using explorer + security subagents
argument-hint: "<area, e.g. auth flow | token issuance | SAML | delegation | admin console>"
---

Audit this area of Vaultic for critical bugs: $ARGUMENTS

Workflow (read-only — do not edit files):
1. In parallel, delegate to:
   - `vaultic-explorer`: map the execution path, files, symbols, tests, and contracts for the area.
   - `vaultic-security`: threat-model the area (authn/authz, IDOR, tenant isolation, injection, XSS, secrets, protocol compliance).
   - `vaultic-identity` as a reviewer ONLY if the area touches OIDC, OAuth, SAML, tokens, MFA, delegation, or hosted pages (tell it not to edit).
2. Verify each reported finding yourself by reading the code. Drop anything you cannot confirm.
3. Produce a ranked list: severity | file:symbol | what breaks | how to reproduce | proposed fix | regression test to add.
4. Finish with the 3 fixes you recommend doing first and ask which to start with.
