"""
gemini_roadmap.py
------------------
Wraps calls to the Gemini API to turn a student's profile + ML prediction +
skill-gap analysis into a fully personalized, structured learning roadmap
(JSON), with no hardcoded content and no assumption about which career the
student is targeting — every field below is read from the actual student
payload at call time.

Requires GEMINI_API_KEY to be set in the environment (.env).
"""

import json
import logging
import os

logger = logging.getLogger(__name__)

MODEL_NAME = "gemini-2.5-flash"

ROADMAP_SCHEMA_INSTRUCTIONS = """
Return ONLY valid JSON (no markdown fences, no commentary) matching exactly
this structure:

{
  "summary": "2-3 sentence personalized overview",
  "weekly_plan": [
    {"week": 1, "focus": "...", "tasks": ["...", "..."], "resources": ["..."]}
  ],
  "daily_schedule": [
    {"day": "Monday", "activities": ["...", "..."]}
  ],
  "monthly_milestones": [
    {"month": 1, "milestone": "...", "success_criteria": "..."}
  ],
  "project_recommendations": [
    {"title": "...", "description": "...", "skills_used": ["..."], "difficulty": "..."}
  ],
  "resume_suggestions": ["...", "..."],
  "linkedin_tips": ["...", "..."],
  "interview_prep": {
    "topics": ["...", "..."],
    "practice_plan": "...",
    "mock_interview_frequency": "..."
  },
  "career_advice": "...",
  "books": ["...", "..."],
  "courses": [{"title": "...", "platform": "...", "link_hint": "..."}],
  "youtube_channels": ["...", "..."],
  "github_repos_to_study": ["...", "..."],
  "kaggle_datasets": ["...", "..."],
  "coding_practice_sites": ["...", "..."],
  "portfolio_recommendations": ["...", "..."]
}
"""


class GeminiRoadmapGenerator:
    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY")
        if not self.api_key:
            raise RuntimeError(
                "GEMINI_API_KEY is not set. Add it to your .env file."
            )
        import google.generativeai as genai  # lazy import: only needed when actually generating
        self._genai = genai
        genai.configure(api_key=self.api_key)
        self.model = genai.GenerativeModel(MODEL_NAME)

    @staticmethod
    def _current_skills_block(student: dict) -> str:
        """Every skill field present on the student, formatted as 'name: x/10'."""
        skill_fields = [
            "python", "sql", "ml_knowledge", "dl_knowledge", "statistics",
            "communication_skills", "problem_solving", "programming_skills",
            "excel", "power_bi", "tableau", "git", "flask", "docker",
        ]
        lines = []
        for field in skill_fields:
            if field in student and student[field] is not None:
                lines.append(f"- {field.replace('_', ' ')}: {student[field]}/10")
        return "\n".join(lines) if lines else "Not provided."

    @staticmethod
    def _weak_skills_block(skill_gap: dict) -> str:
        """Skills below the target role's required level, from the skill-gap analysis."""
        missing = skill_gap.get("missing_skills", [])
        if not missing:
            return "No significant weak skills identified for this role."
        lines = [
            f"- {m['skill'].replace('_', ' ')}: currently {m['current_level']}/10, "
            f"role requires {m['required_level']}/10 (gap {m['gap']}, difficulty {m.get('difficulty', 'Medium')})"
            for m in missing
        ]
        return "\n".join(lines)

    def _build_prompt(self, student: dict, prediction: dict, skill_gap: dict) -> str:
        career_goal = student.get("career_goal") or "Not specified"

        return f"""
You are an expert career mentor and curriculum designer for Computer Science
students in India. Generate a fully personalized, non-generic 6-month
learning roadmap for the student described below. Do not use placeholder
text, and do not assume any career goal other than the one explicitly given —
every field must reflect this specific student's actual profile, chosen
career, and measured skill gaps.

TARGET CAREER GOAL (the student chose this — build the entire roadmap around it):
{career_goal}

CURRENT SKILLS (self-rated, 0-10 scale):
{self._current_skills_block(student)}

WEAK SKILLS (gap between current level and what "{career_goal}" requires):
{self._weak_skills_block(skill_gap)}

PREFERRED DOMAIN: {student.get('preferred_domain', 'Not specified')}
LEARNING STYLE: {student.get('learning_style', 'Not specified')}
DAILY STUDY HOURS: {student.get('daily_study_hours', 'Not specified')}
PROJECTS COMPLETED SO FAR: {student.get('projects_completed', 'Not specified')}
HAS INTERNSHIP EXPERIENCE: {'Yes' if student.get('internship_experience') else 'No'}

FULL STUDENT PROFILE (for additional context):
{json.dumps(student, indent=2)}

ML MODEL PREDICTION:
Learning Level: {prediction.get('learning_level')}
Confidence: {prediction.get('confidence')}

FULL SKILL GAP ANALYSIS:
{json.dumps(skill_gap, indent=2)}

Every part of the roadmap — weekly plan, projects, resources, resume tips,
interview prep — must target "{career_goal}" specifically, prioritize
closing the weak skills listed above, and respect the student's preferred
domain, learning style, and available study hours.

{ROADMAP_SCHEMA_INSTRUCTIONS}
"""

    def generate(self, student: dict, prediction: dict, skill_gap: dict) -> dict:
        prompt = self._build_prompt(student, prediction, skill_gap)

        try:
            response = self.model.generate_content(
                prompt,
                generation_config={
                    "temperature": 0.8,
                    "response_mime_type": "application/json",
                },
            )
            raw_text = response.text.strip()
            raw_text = raw_text.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            return json.loads(raw_text)
        except json.JSONDecodeError:
            logger.error("Gemini returned non-JSON content, raw: %s", raw_text[:500])
            raise
        except Exception as exc:  # noqa: BLE001
            logger.error("Gemini roadmap generation failed: %s", exc)
            raise
