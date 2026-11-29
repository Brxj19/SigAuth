# Feature: Developer Documentation

**Status:** Draft
**Priority:** P1 (Tier 1 — market entry)
**Depends on:** All other Tier 0 and Tier 1 features (documented as they ship)

## Overview

Developer documentation is the product's sales team for open-source software. If a developer can't integrate Vaultic in under 30 minutes by reading the docs, they'll switch to Auth0 or Clerk. The docs must be clear, complete, copy-pasteable, and honest about what works and what doesn't.

Vaultic's docs cover three audiences:
1. **App developers** — integrating Vaultic into their SaaS app (most common)
2. **Self-hosters** — deploying Vaultic on their own infrastructure
3. **Contributors** — understanding the codebase to submit PRs

---

## Requirements

### DOCS-01: Documentation Site (HIGH)

- The documentation MUST be a static site built with a modern docs framework.
- Recommended: **Astro Starlight** (fast, Markdown-based, built-in search, good DX).
- Alternatives: Docusaurus, MkDocs Material. The choice SHOULD favor minimal JavaScript and fast page loads.
- The docs MUST be hosted at `docs.vaultic.dev` (or `vaultic.dev/docs`).
- The docs MUST be versioned (at minimum: "latest" and one prior version).
- The source MUST live in the main repository under `docs/` (monorepo, not a separate repo).

### DOCS-02: Quick Start Guide (HIGH)

- The docs MUST include a "Quick Start" page that takes a developer from zero to a working login in under 15 minutes.
- The quick start MUST cover:
  1. Run Vaultic locally (Docker Compose one-liner)
  2. Create an organization and application via the admin console
  3. Add `@vaultic/sdk` to a React app
  4. Implement login/logout
  5. Protect an API route with the Python SDK
- Every code snippet MUST be copy-pasteable and tested.
- The quick start MUST NOT require reading any other page first.

### DOCS-03: Integration Guides (HIGH)

Dedicated guides for each supported framework:

| Guide | Audience | Key content |
|---|---|---|
| React SPA | Frontend devs | `@vaultic/react`, PKCE, protected routes |
| Next.js | Fullstack devs | Server-side token validation, middleware |
| FastAPI | Backend devs | `vaultic` Python SDK, `Depends(auth.require_auth)` |
| Django | Backend devs | `VaulticBackend`, DRF integration |
| Flask | Backend devs | `VaulticFlask` extension |
| Plain JavaScript | Frontend devs | `@vaultic/sdk` without a framework |
| Mobile (React Native) | Mobile devs | PKCE flow, secure storage, deep links |

- Each guide MUST include: prerequisites, installation, configuration, complete working example, common errors.
- Code examples MUST be in TypeScript (with JS toggle) for frontend, Python for backend.

### DOCS-04: API Reference (HIGH)

- The docs MUST include a complete API reference for every public endpoint.
- The reference MUST be auto-generated from the FastAPI OpenAPI spec (`/openapi.json`).
- Each endpoint MUST show: method, path, description, request parameters, request body schema, response schema, example request (curl), example response.
- The API reference MUST be organized by resource: Auth, Users, Organizations, Applications, Roles, Groups, Webhooks, SAML.

### DOCS-05: Concept Pages (MEDIUM)

Explanatory pages for developers who need to understand how things work:

- **Authentication Flows** — OIDC Authorization Code + PKCE, refresh tokens, browser SSO, MFA
- **Multi-Tenancy** — Organizations, how tenant isolation works, shared vs. isolated users
- **Permissions & Roles** — The permission model, role hierarchy, token narrowing, wildcard permissions
- **SAML SSO** — How SAML integration works, what the org admin configures, JIT provisioning
- **Webhooks** — Event types, signature verification (with code example), retry behavior
- **Social Login** — Google, GitHub, Microsoft setup and account linking
- **Security Model** — Token storage, CSRF protection, rate limiting, what Vaultic does to keep data safe

- Concept pages MUST include diagrams (sequence diagrams for flows, architecture diagrams for multi-tenancy).
- Diagrams MUST be in Mermaid (renders natively in most doc frameworks and GitHub).

### DOCS-06: Self-Hosting Guide (MEDIUM)

- The docs MUST include a self-hosting section covering:
  - **Docker Compose** — production-ready compose file, environment variables, TLS setup
  - **Kubernetes** — Helm chart or plain manifests (Tier 2, but document the plan)
  - **Environment Variables** — complete reference of every config setting with defaults and descriptions
  - **Database Setup** — PostgreSQL requirements, migrations, backup recommendations
  - **Redis Setup** — What Vaultic uses Redis for, persistence requirements
  - **Upgrade Guide** — How to upgrade between versions, migration notes

### DOCS-07: Admin Console Guide (MEDIUM)

- The docs MUST include screenshots and walkthroughs for common admin tasks:
  - Creating an organization
  - Registering an application (client_id, redirect URIs)
  - Configuring SAML SSO
  - Setting up social login providers
  - Managing users, roles, and groups
  - Configuring webhooks
  - Customizing branding

### DOCS-08: Contributing Guide (LOW)

- The docs MUST include a contributing section:
  - Local development setup (clone, Docker Compose, seed data)
  - Project structure overview (what's in each directory)
  - How to run tests
  - PR process and code review expectations
  - Architecture Decision Records (ADRs) for major design decisions

---

## Content Standards

- Use second person ("you") not third person ("the developer").
- Use present tense ("Vaultic validates the token") not future ("Vaultic will validate").
- Every code block MUST specify the language for syntax highlighting.
- Keep paragraphs short (3-4 sentences max).
- Use admonitions (note, warning, tip) sparingly — if everything is highlighted, nothing is.
- Link between related pages liberally.

---

## Out of Scope

- Interactive API playground (Swagger UI is sufficient for Tier 1) — Tier 2
- Video tutorials — Tier 2
- Internationalized docs (non-English) — Tier 3
- SDK auto-generated reference docs (TypeDoc, Sphinx) — Tier 2
- Changelog / release notes automation — Tier 2

---

## Decisions (resolved)

- [x] **Docs framework:** Astro Starlight. Fast, minimal JS, great dark mode + built-in search, easy OpenAPI/code tabs, modern developer-tool aesthetic.
- [x] **Repo location:** Main monorepo (`docs/`) with path-filtered CI deployment so docs PRs stay atomic with API/feature PRs.
- [x] **API reference:** Hybrid — auto-generate endpoint/schema reference from FastAPI's `openapi.json` (Scalar or Starlight OpenAPI plugin), and hand-write conceptual guides, quickstarts, and integration tutorials.
