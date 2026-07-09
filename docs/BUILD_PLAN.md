# Build Plan

## Done (this pass)

- [x] Synthetic 1500-row student dataset with correlated, realistic skill
      distributions (`datasets/generate_dataset.py`)
- [x] ML pipeline: Decision Tree / Random Forest / Logistic Regression,
      compared on held-out accuracy, best model auto-selected and persisted
      with joblib (`backend/models/train_model.py`)
- [x] Inference service loading saved artifacts (`backend/utils/predictor.py`)
- [x] Skill-gap analysis engine with role-requirement baselines
      (`backend/utils/skill_gap.py`)
- [x] Gemini roadmap generator with a strict JSON schema prompt, no
      hardcoded roadmap content (`backend/utils/gemini_roadmap.py`)
- [x] Flask app + REST API wiring all of the above, tested end-to-end
      (`backend/app.py`)
- [x] Fixed Flask template/static folder resolution (they live at project
      root, not under `backend/` — the original placeholder pass had this
      bug latent since only API routes were tested, not `/`).
- [x] Full frontend single-page app (`templates/index.html`,
      `static/css/style.css`, `static/js/script.js`): glassmorphism SaaS
      design, animated gradient background, dark/light mode, sticky glass
      navbar, hero, multi-step assessment form, career-goal cards, staged
      loading animation, results dashboard (confidence ring, skill-gap
      chart, weekly-milestone timeline with localStorage progress
      tracking, resource tabs, print-based PDF export). Wired to
      `/api/predict`, `/api/skill-gap`, and `/api/generate-roadmap`, and
      verified against the live server with the exact payload shape the
      JS produces, including field-name parity checks against the backend.

## Next

1. **Auth & sessions** — Flask-Login + Flask-SQLAlchemy, signup/login/logout,
   password hashing, session-protected dashboard routes.
2. **History** — SQLite table storing each generated roadmap per user;
   a history view to browse past reports (frontend has no history UI yet).
3. **Server-rendered PDF** — current "Download PDF" uses the browser print
   dialog with print-specific CSS. A reportlab/WeasyPrint export with
   charts embedded as images would look consistent across browsers.
4. **Real chart library (optional)** — skill-gap and confidence visuals are
   hand-built SVG/CSS (no CDN dependency, renders identically offline).
   Swapping in Chart.js/Plotly per the original tech stack is possible if
   richer chart types (radar, gauge) are wanted.
5. **Deployment** — gunicorn entrypoint, `render.yaml`/Procfile, environment
   variable setup on Render.

## Why the frontend was built in one pass, but auth/history/PDF weren't

The SPA (form → API calls → dashboard) is one cohesive flow with a lot of
cross-file consistency to get right (field names, IDs, career-goal strings)
— safer to build and verify together than piecemeal. It's now tested against
the live Flask server. Auth, history, and a server-rendered PDF are separate
subsystems with their own state/storage concerns, better added incrementally
in Claude Code where each can be run and checked as it's built.
