---
paths:
  - "frontend/**/*.{js,jsx,ts,tsx,css}"
---

# Frontend rules (React 18 Admin Console)

- React 18 with Vite 5.4 and Tailwind CSS. All work in `frontend/`.
- API calls through Axios in `frontend/src/api/`. Auth token injection and 401 handling via context interceptors.
- Pages in `frontend/src/pages/`, shared components in `frontend/src/components/`.
- Keep component state minimal. Derive from props and API data.
- Provide loading, empty, error, and unauthorized states for every data view.
- Responsive design; WCAG 2.1 AA accessible; keyboard-navigable.
- Never use `dangerouslySetInnerHTML` with user-supplied data.
- Branding config in `frontend/src/branding.js`.
- NOTE: Hosted auth pages (login, MFA, consent) are Jinja2 templates in `backend/app/templates/`, NOT React.
