---
paths:
  - "backend/**/*.py"
  - "backend/alembic/**"
---

# Backend rules (FastAPI / async SQLAlchemy)

- Routes in `backend/app/routers/` stay thin; logic goes in `backend/app/services/`.
- Child resources must be loaded with their parent's ID in the WHERE clause (org_id scoping).
- Use CSRF protection for state-changing requests from browser sessions.
- Use Python-side UTC datetimes; never assign `func.now()` to attributes you read after flush.
- Every mutation that changes permissions, credentials, or org/app lifecycle records an audit event.
- Schema changes need an Alembic migration in `backend/alembic/versions/`; never edit an already-merged migration.
- Tests live in `backend/tests/`; run a single file with `cd backend && .venv/bin/python -m pytest tests/<file>.py -q`.
- Lint: ruff (line length 100). Format: `cd backend && .venv/bin/python -m ruff format .`.
- Config via Pydantic Settings in `backend/app/config.py`; secrets from environment only.
