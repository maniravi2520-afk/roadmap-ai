"""
app.py
------
Flask application entrypoint. Exposes REST API routes for:
  - predicting a student's learning level (ML)
  - running skill-gap analysis
  - generating a personalized roadmap (Gemini)
  - a combined endpoint that does all three in one call

Frontend pages (dashboard, landing page, forms) are built out under
templates/ and static/.
"""

import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

from utils.predictor import LearningLevelPredictor
from utils.skill_gap import analyze_skill_gap, ROLE_REQUIREMENTS
from utils.gemini_roadmap import GeminiRoadmapGenerator

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# templates/ and static/ live at the project root (one level up from backend/),
# not inside backend/, so point Flask at them explicitly.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
app = Flask(
    __name__,
    template_folder=str(PROJECT_ROOT / "templates"),
    static_folder=str(PROJECT_ROOT / "static"),
)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-change-me")

# Load the ML predictor once at startup (fails loudly if artifacts missing).
try:
    predictor = LearningLevelPredictor()
    logger.info("Loaded model: %s", predictor.metadata["best_model"])
except FileNotFoundError:
    predictor = None
    logger.warning(
        "No trained model artifacts found. Run backend/models/train_model.py first."
    )

# Required profile fields for roadmap generation. Skills are validated
# separately (at least one skill field must be present and non-negative) so
# this list stays limited to core identity/academic fields.
REQUIRED_PROFILE_FIELDS = ["department", "year", "cgpa"]

# A student is considered to have "entered skills" if at least this many
# distinct skill fields are present in the payload (matches the frontend's
# skill-assessment card set, but doesn't hardcode the exact list so custom
# skills the frontend adds later don't need a backend change).
KNOWN_SKILL_FIELDS = [
    "python", "sql", "ml_knowledge", "dl_knowledge", "statistics",
    "communication_skills", "problem_solving", "programming_skills",
    "excel", "power_bi", "tableau", "git", "flask", "docker",
]
MIN_SKILLS_REQUIRED = 5


def validate_student_payload(student: dict) -> list[str]:
    """Returns a list of human-readable validation error messages. Empty list = valid."""
    errors = []

    if not isinstance(student, dict):
        return ["Request body must include a 'student' object."]

    career_goal = (student.get("career_goal") or "").strip()
    if not career_goal:
        errors.append(
            "career_goal is required — the user must select a career role before "
            "generating a roadmap. The backend will never default this to a specific role."
        )

    for field in REQUIRED_PROFILE_FIELDS:
        if student.get(field) in (None, ""):
            errors.append(f"'{field}' is required.")

    skills_present = sum(
        1 for f in KNOWN_SKILL_FIELDS
        if student.get(f) is not None and str(student.get(f)) != ""
    )
    if skills_present < MIN_SKILLS_REQUIRED:
        errors.append(
            f"At least {MIN_SKILLS_REQUIRED} skill ratings are required "
            f"(got {skills_present})."
        )

    return errors


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/dashboard")
def dashboard():
    return render_template("dashboard.html")


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({
        "status": "ok",
        "model_loaded": predictor is not None,
        "gemini_configured": bool(os.environ.get("GEMINI_API_KEY")),
        "supported_career_goals": list(ROLE_REQUIREMENTS.keys()),
    })


@app.route("/api/career-goals", methods=["GET"])
def career_goals():
    """Lets the frontend fetch the supported role list instead of hardcoding
    it twice, if desired. Frontend currently keeps its own copy in sync,
    but this endpoint is available for that to be simplified later."""
    return jsonify({"career_goals": list(ROLE_REQUIREMENTS.keys())})


@app.route("/api/predict", methods=["POST"])
def predict():
    if predictor is None:
        return jsonify({"error": "Model not trained. Run train_model.py first."}), 503

    student = request.get_json(force=True)
    if not student:
        return jsonify({"error": "Request body must be JSON student profile."}), 400

    try:
        result = predictor.predict(student)
        return jsonify(result)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Prediction failed")
        return jsonify({"error": str(exc)}), 500


@app.route("/api/skill-gap", methods=["POST"])
def skill_gap():
    payload = request.get_json(force=True)
    if not payload:
        return jsonify({"error": "Request body must be JSON."}), 400

    student = payload.get("student", {})
    # career_goal must come from the student's own selection — never assumed.
    career_goal = payload.get("career_goal") or student.get("career_goal", "")

    if not (career_goal or "").strip():
        return jsonify({
            "error": "career_goal is required. The user must select a career "
                     "role before running skill-gap analysis."
        }), 400

    try:
        result = analyze_skill_gap(student, career_goal)
        return jsonify({
            "career_goal": result.career_goal,
            "used_fallback": result.used_fallback,
            "missing_skills": result.missing_skills,
            "priority_skills": result.priority_skills,
            "learning_sequence": result.learning_sequence,
            "estimated_completion_weeks": result.estimated_completion_weeks,
        })
    except Exception as exc:  # noqa: BLE001
        logger.exception("Skill gap analysis failed")
        return jsonify({"error": str(exc)}), 500


@app.route("/api/generate-roadmap", methods=["POST"])
def generate_roadmap():
    """
    Combined pipeline: ML prediction -> skill gap analysis -> Gemini roadmap.
    Expects JSON body: {"student": {...full profile, including career_goal...}}

    Validates that a career goal was actually chosen and that the profile
    is reasonably complete before doing any work — generation is refused
    (400) otherwise rather than silently substituting a default role.
    """
    payload = request.get_json(force=True)
    student = payload.get("student") if payload else None

    validation_errors = validate_student_payload(student)
    if validation_errors:
        return jsonify({"error": "Validation failed.", "details": validation_errors}), 400

    if predictor is None:
        return jsonify({"error": "Model not trained. Run train_model.py first."}), 503

    try:
        prediction = predictor.predict(student)

        career_goal = student.get("career_goal", "")
        gap_result = analyze_skill_gap(student, career_goal)
        gap_payload = {
            "career_goal": gap_result.career_goal,
            "used_fallback": gap_result.used_fallback,
            "missing_skills": gap_result.missing_skills,
            "priority_skills": gap_result.priority_skills,
            "learning_sequence": gap_result.learning_sequence,
            "estimated_completion_weeks": gap_result.estimated_completion_weeks,
        }

        generator = GeminiRoadmapGenerator()
        roadmap = generator.generate(student, prediction, gap_payload)

        return jsonify({
            "prediction": prediction,
            "skill_gap": gap_payload,
            "roadmap": roadmap,
        })
    except RuntimeError as exc:
        # e.g. missing GEMINI_API_KEY
        return jsonify({"error": str(exc)}), 503
    except Exception as exc:  # noqa: BLE001
        logger.exception("Roadmap generation pipeline failed")
        return jsonify({"error": str(exc)}), 500


import os

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)