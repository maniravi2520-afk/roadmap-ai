"""
skill_gap.py
------------
Compares a student's current skills against the skills required for their
*chosen* career goal, and produces a structured gap analysis: missing
skills, priority ranking, suggested learning sequence, difficulty, and a
rough completion-time estimate.

IMPORTANT: career_goal always comes from the caller (ultimately
student.career_goal, chosen by the user in the frontend). There is no
default role here — an unrecognized or missing career_goal falls back to a
clearly-generic baseline, never silently to "Data Analyst" or any other
specific role.
"""

from dataclasses import dataclass, field

# Required skill baselines (0-10 scale) per career goal. Keys must match the
# career options offered in the frontend's searchable role picker exactly.
ROLE_REQUIREMENTS: dict[str, dict[str, float]] = {
    "Data Analyst": {
        "python": 6, "sql": 8, "statistics": 6, "communication_skills": 7,
        "ml_knowledge": 3, "problem_solving": 6, "excel": 7, "power_bi": 6,
        "tableau": 5,
    },
    "Data Scientist": {
        "python": 8, "sql": 7, "statistics": 8, "ml_knowledge": 8,
        "dl_knowledge": 5, "problem_solving": 8, "communication_skills": 5,
    },
    "Machine Learning Engineer": {
        "python": 8, "ml_knowledge": 8, "dl_knowledge": 7, "statistics": 7,
        "problem_solving": 8, "git": 6, "docker": 5,
    },
    "AI Engineer": {
        "python": 8, "ml_knowledge": 8, "dl_knowledge": 8, "statistics": 6,
        "problem_solving": 8, "docker": 5, "git": 6,
    },
    "Python Developer": {
        "python": 8, "problem_solving": 7, "sql": 5, "communication_skills": 5,
        "flask": 6, "git": 6,
    },
    "Software Engineer": {
        "python": 7, "problem_solving": 8, "communication_skills": 6,
        "sql": 5, "git": 7,
    },
    "Full Stack Developer": {
        "python": 6, "problem_solving": 7, "communication_skills": 6,
        "sql": 5, "flask": 5, "git": 6,
    },
    "Backend Developer": {
        "python": 7, "sql": 6, "problem_solving": 7, "flask": 6,
        "docker": 5, "git": 6,
    },
    "Frontend Developer": {
        "problem_solving": 6, "communication_skills": 6, "git": 6, "python": 4,
    },
    "Cloud Engineer": {
        "python": 6, "problem_solving": 7, "sql": 5, "communication_skills": 5,
        "docker": 6, "git": 6,
    },
    "DevOps Engineer": {
        "python": 6, "problem_solving": 7, "sql": 4, "communication_skills": 5,
        "docker": 7, "git": 7,
    },
    "Cybersecurity Analyst": {
        "python": 6, "problem_solving": 7, "communication_skills": 6,
        "sql": 5, "git": 5,
    },
    "Business Analyst": {
        "sql": 7, "communication_skills": 8, "statistics": 6,
        "problem_solving": 6, "excel": 7, "power_bi": 6,
    },
    "Data Engineer": {
        "python": 8, "sql": 8, "statistics": 5, "problem_solving": 7,
        "docker": 6, "git": 6,
    },
    "Mobile App Developer": {
        "python": 5, "problem_solving": 7, "communication_skills": 5, "git": 6,
    },
}

# Generic baseline used only when career_goal is missing or not recognized —
# never a stand-in for a specific role.
GENERIC_FALLBACK_REQUIREMENTS = {
    "python": 6, "problem_solving": 6, "communication_skills": 6,
}

# Rough weeks-to-close-one-point-of-gap, used for time estimates.
WEEKS_PER_POINT = 1.5

DIFFICULTY_BY_SKILL = {
    "dl_knowledge": "Hard",
    "ml_knowledge": "Hard",
    "docker": "Hard",
    "statistics": "Medium",
    "sql": "Medium",
    "python": "Medium",
    "problem_solving": "Medium",
    "flask": "Medium",
    "power_bi": "Medium",
    "tableau": "Medium",
    "communication_skills": "Easy",
    "excel": "Easy",
    "git": "Easy",
}


@dataclass
class SkillGapResult:
    career_goal: str = ""
    used_fallback: bool = False
    missing_skills: list[dict] = field(default_factory=list)
    priority_skills: list[str] = field(default_factory=list)
    learning_sequence: list[str] = field(default_factory=list)
    estimated_completion_weeks: float = 0.0


def analyze_skill_gap(student: dict, career_goal: str) -> SkillGapResult:
    """
    student: dict with skill fields matching ROLE_REQUIREMENTS keys
             (e.g. python, sql, statistics, ml_knowledge, dl_knowledge,
             communication_skills, problem_solving, excel, power_bi,
             tableau, git, flask, docker) on a 0-10 scale.
    career_goal: the role the user selected in the frontend. Must match a
                 key in ROLE_REQUIREMENTS to get a role-specific baseline;
                 anything else (including empty string) uses a clearly
                 generic fallback rather than defaulting to a specific role.
    """
    career_goal = (career_goal or "").strip()
    used_fallback = career_goal not in ROLE_REQUIREMENTS
    requirements = ROLE_REQUIREMENTS.get(career_goal, GENERIC_FALLBACK_REQUIREMENTS)

    gaps = []
    for skill, required_level in requirements.items():
        current_level = float(student.get(skill, 0))
        gap = round(required_level - current_level, 2)
        if gap > 0:
            gaps.append({
                "skill": skill,
                "current_level": current_level,
                "required_level": required_level,
                "gap": gap,
                "difficulty": DIFFICULTY_BY_SKILL.get(skill, "Medium"),
            })

    # Priority: bigger gap on a required skill for the role ranks higher.
    gaps.sort(key=lambda g: g["gap"], reverse=True)

    priority_skills = [g["skill"] for g in gaps[:3]]
    learning_sequence = [g["skill"] for g in gaps]
    total_gap_points = sum(g["gap"] for g in gaps)
    estimated_weeks = round(total_gap_points * WEEKS_PER_POINT, 1)

    return SkillGapResult(
        career_goal=career_goal,
        used_fallback=used_fallback,
        missing_skills=gaps,
        priority_skills=priority_skills,
        learning_sequence=learning_sequence,
        estimated_completion_weeks=estimated_weeks,
    )
