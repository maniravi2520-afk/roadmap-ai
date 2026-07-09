"""
generate_dataset.py
--------------------
Generates a realistic synthetic dataset of student academic/skill profiles
used to train the Learning Level prediction models.

Run:
    python generate_dataset.py

Output:
    datasets/student_learning_data.csv
"""

import numpy as np
import pandas as pd
from pathlib import Path

RANDOM_SEED = 42
N_STUDENTS = 1500

np.random.seed(RANDOM_SEED)

DEPARTMENTS = ["CSE", "IT", "ECE", "EEE", "Mechanical", "Civil", "AI & DS"]
LEARNING_STYLES = ["Visual", "Reading/Writing", "Hands-on", "Auditory", "Mixed"]
CAREER_GOALS = [
    "Data Analyst", "Data Scientist", "Python Developer", "ML Engineer",
    "Full Stack Developer", "Software Engineer", "Business Analyst",
    "Cloud Engineer", "DevOps Engineer", "QA Automation Engineer",
]
DOMAINS = [
    "Data Analytics", "Machine Learning", "Web Development",
    "Cloud Computing", "Cybersecurity", "Data Science", "Backend Development",
]
COMPANIES = [
    "TCS", "Infosys", "Wipro", "Google", "Amazon", "Microsoft",
    "Zoho", "Freshworks", "Deloitte", "Accenture", "Startup / Product Company",
]


def clip(arr, lo=0, hi=10):
    return np.clip(arr, lo, hi)


def generate_row(idx: int) -> dict:
    # Latent "ability" factor drives correlated skill scores (more realistic
    # than fully independent random columns).
    ability = np.random.normal(loc=5.5, scale=2.0)

    cgpa = round(np.clip(np.random.normal(7.2 + ability * 0.15, 0.8), 5.0, 10.0), 2)
    year = np.random.choice([1, 2, 3, 4], p=[0.15, 0.25, 0.3, 0.3])
    age = 17 + year + np.random.choice([0, 1])

    programming = round(clip(np.random.normal(ability, 1.5)), 1)
    communication = round(clip(np.random.normal(5.0 + ability * 0.3, 1.8)), 1)
    problem_solving = round(clip(np.random.normal(ability, 1.6)), 1)
    python = round(clip(np.random.normal(ability * 0.9, 1.7)), 1)
    sql = round(clip(np.random.normal(ability * 0.7, 2.0)), 1)
    statistics = round(clip(np.random.normal(ability * 0.6, 2.0)), 1)
    ml_knowledge = round(clip(np.random.normal(ability * 0.5 - 1, 2.0)), 1)
    dl_knowledge = round(clip(ml_knowledge * 0.7 + np.random.normal(0, 1.2)), 1)

    projects_completed = int(np.clip(np.random.poisson(1 + ability * 0.4), 0, 12))
    internship_experience = int(np.random.rand() < (0.15 + ability * 0.05))
    daily_study_hours = round(np.clip(np.random.normal(2.5 + ability * 0.2, 1.2), 0.5, 8), 1)

    learning_style = np.random.choice(LEARNING_STYLES)
    career_goal = np.random.choice(CAREER_GOALS)
    preferred_domain = np.random.choice(DOMAINS)
    target_company = np.random.choice(COMPANIES)
    department = np.random.choice(DEPARTMENTS)

    # Composite scores
    current_skill_score = round(
        clip(
            0.2 * programming + 0.15 * python + 0.15 * sql + 0.1 * statistics
            + 0.15 * problem_solving + 0.1 * ml_knowledge + 0.15 * communication,
            0, 10,
        ), 2,
    )

    job_readiness_score = round(
        clip(
            0.35 * current_skill_score
            + 0.15 * (cgpa)
            + 0.15 * projects_completed
            + 0.15 * (internship_experience * 10)
            + 0.20 * communication,
            0, 10,
        ), 2,
    )

    # Ground-truth label derived from a threshold rule + noise, this is what
    # the ML models will learn to approximate.
    composite = 0.6 * current_skill_score + 0.4 * job_readiness_score
    composite += np.random.normal(0, 0.6)  # label noise

    if composite < 4.2:
        learning_level = "Beginner"
    elif composite < 7.0:
        learning_level = "Intermediate"
    else:
        learning_level = "Advanced"

    return {
        "student_id": idx,
        "student_name": f"Student_{idx:04d}",
        "age": age,
        "department": department,
        "year": year,
        "cgpa": cgpa,
        "programming_skills": programming,
        "communication_skills": communication,
        "problem_solving": problem_solving,
        "python": python,
        "sql": sql,
        "statistics": statistics,
        "ml_knowledge": ml_knowledge,
        "dl_knowledge": dl_knowledge,
        "projects_completed": projects_completed,
        "internship_experience": internship_experience,
        "daily_study_hours": daily_study_hours,
        "learning_style": learning_style,
        "career_goal": career_goal,
        "preferred_domain": preferred_domain,
        "target_company": target_company,
        "current_skill_score": current_skill_score,
        "job_readiness_score": job_readiness_score,
        "learning_level": learning_level,
    }


def main():
    rows = [generate_row(i) for i in range(1, N_STUDENTS + 1)]
    df = pd.DataFrame(rows)

    out_path = Path(__file__).parent / "student_learning_data.csv"
    df.to_csv(out_path, index=False)

    print(f"Generated {len(df)} student records -> {out_path}")
    print(df["learning_level"].value_counts(normalize=True).round(3))


if __name__ == "__main__":
    main()
