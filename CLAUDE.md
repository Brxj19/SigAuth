@AGENTS.md

# Claude Code notes for Vaultic

AGENTS.md above is the shared rulebook for every coding agent. This section only
translates its terms into Claude Code mechanics. If the two conflict,
AGENTS.md wins on product/security rules; this file wins on tooling mechanics.

## Commands (run from repo root)

- Backend deps: `make backend-sync` · Frontend deps: `make frontend-install`
- Backend dev: `make backend-dev` (uvicorn with reload, port 8000)
- Frontend dev: `make frontend-dev` (Vite, port 3000)
- Full stack: `make up` / `make down` / `make logs` / `make ps`
- Database: `make migrate`, `make migration name="..."`, `make seed`, `make resetdb`
- Quality: `make lint`, `make format`
- Backend test: `cd backend && .venv/bin/python -m pytest tests/<file>.py -k <name>`
- Frontend test: `cd frontend && npx vitest run` (when tests exist)
- Slash commands in this repo: `/check`, `/audit <area>`, `/fix-bug <description>`, `/ship`

## Subagents (replaces the Codex "spawn" workflow)

Agent names map to Claude subagents in `.claude/agents/`:
`vaultic-lead`, `vaultic-explorer`, `vaultic-security`, `vaultic-identity`,
`vaultic-backend`, `vaultic-frontend`, `vaultic-qa`, `vaultic-operations`.

- Phase A (discover): delegate to `vaultic-explorer`, plus `vaultic-identity` and/or
  `vaultic-security` when the task touches OIDC, OAuth, SAML, tokens, MFA, sessions,
  delegation, auth, permissions, tenant isolation, or input parsing.
  These run read-only and can run in parallel.
- Phase B (plan): you (the main session) synthesize the plan. Use plan mode for
  medium/high-risk work and get the user's approval before editing.
- Phase C (implement): at most two write-capable subagents at once, with disjoint file
  ownership. Never give two subagents the same migration chain, auth module,
  protocol endpoint, or compose file.
- Phase D (review): `vaultic-qa` on the diff; `vaultic-security` again for high-risk diffs.
- Small, single-area fixes: work directly in the main session; no subagents needed.

## Working rules

- Spec-driven development: research → spec → tests → code. Don't skip steps.
- Every bug fix ships with a regression test that fails before the fix.
- Authorization changes: test viewer/member/manager/admin/unauthenticated/wrong-org/inactive-user cases.
- Never read or print `.env` files, tokens, or signing keys. Use `.env.example`.
- A PostToolUse hook auto-formats edited files (ruff / prettier); don't fight it.
- Skills from Emil Kowalski are installed in `.agents/skills/` for UI work.

## Backend (FastAPI + async SQLAlchemy)

- Routes in `backend/app/routers/` stay thin; logic in `backend/app/services/`.
- Models in `backend/app/models/`, schemas in `backend/app/schemas/`.
- Config via Pydantic Settings in `backend/app/config.py`.
- Hosted auth pages: Jinja2 templates in `backend/app/templates/` (NOT React).

## Frontend (React 18 Admin Console)

- Vite 5.4 + Tailwind CSS + Axios in `frontend/`.
- Pages in `frontend/src/pages/`, components in `frontend/src/components/`.
- Auth context in `frontend/src/contexts/`, API layer in `frontend/src/api/`.

## Specs

All 36 feature specs (4 tiers, 68 files) are in `specs/features/`. Read the relevant
spec before implementing any feature. Key specs:
- `specs/features/hosted-pages/spec.md` — hosted auth page requirements
- `specs/features/agent-identity/spec.md` — AI agent delegation tokens (AGENT-01–07)
- `specs/features/oidc-compliance/spec.md` — OIDC/OAuth protocol requirements
- `specs/features/permission-rework/spec.md` — RBAC model

## Git delivery

The AGENTS.md "Phase delivery" workflow runs only when the user invokes `/ship` or
explicitly asks to deliver. Always stop and ask before `gh pr merge`. Never push to
`main` directly and never force-push.

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

Rules:
- When graphify-out/graph.json exists, run `graphify query "<question>"` before your first grep, search or source-file read for a codebase question, and put this rule in every subagent prompt that explores code. Read raw files only for lines the graph or an earlier read already located. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. When the answer is under a Markdown heading, `graphify section "<heading>"` prints that section's text, so the .md need not be opened. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).
- A committed graphify-out/graph.json is rewritten whole on every build, so a large diff to it in a pull request is expected. Do not flag it as churn or suggest skipping the graph rebuild or its hooks.
