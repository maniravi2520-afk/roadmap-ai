# RoadmapAI — AI-Powered Personalized Student Learning Roadmap Generator

Predicts a student's learning level with ML, runs a skill-gap analysis
against their career goal, and generates a fully personalized 6-month
roadmap via the Gemini API.

## Status

**Backend + ML core: working end-to-end.** Frontend (SaaS dashboard,
landing page, auth, PDF export) is scaffolded but not yet built — see
`docs/BUILD_PLAN.md`.

## Quickstart

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env              # then add your GEMINI_API_KEY

python datasets/generate_dataset.py
python backend/models/train_model.py

cd backend
python app.py                     # http://127.0.0.1:5000
```

## API

| Method | Route | Purpose |
|---|---|---|
| GET | `/api/health` | Model/Gemini config status |
| POST | `/api/predict` | Predict learning level (Beginner/Intermediate/Advanced) + confidence |
| POST | `/api/skill-gap` | Missing skills, priority skills, learning sequence, time estimate |
| POST | `/api/generate-roadmap` | Full pipeline: predict → skill gap → Gemini roadmap JSON |

Example `/api/predict` body — see `docs/API.md` for the full field list and
`/api/generate-roadmap` example.

## Project structure

```
roadmap-ai/
├── backend/
│   ├── app.py                  # Flask app + routes
│   ├── models/
│   │   ├── train_model.py      # trains DT / RF / LogReg, picks best, saves artifacts
│   │   └── artifacts/          # generated: best_model.joblib, scaler, encoders, metadata.json
│   ├── utils/
│   │   ├── predictor.py        # loads artifacts, runs inference
│   │   ├── skill_gap.py        # role-requirement comparison logic
│   │   └── gemini_roadmap.py   # Gemini prompt + JSON roadmap generation
│   └── api/                    # reserved for auth/history routes (next phase)
├── datasets/
│   └── generate_dataset.py     # synthetic 1500-student dataset generator
├── templates/                  # Flask/Jinja pages (landing + dashboard placeholders)
├── static/{css,js,images}/     # frontend assets (next phase)
└── docs/
    └── BUILD_PLAN.md
```

## Model comparison (current run)

Decision Tree, Random Forest, and Logistic Regression are trained and
compared on held-out accuracy; the best is auto-selected and persisted.
Latest run: Random Forest ≈ 82% accuracy — see
`backend/models/artifacts/metadata.json` for exact numbers and the
full per-class report.

## Deployment

Set `GEMINI_API_KEY` and `SECRET_KEY` as environment variables on your host
(e.g. Render). A `Procfile`/`render.yaml` and a production WSGI entrypoint
(gunicorn) are on the build plan — add before deploying, since the Flask
dev server used here is not production-safe.
