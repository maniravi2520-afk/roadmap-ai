"""
train_model.py
---------------
Trains and compares Decision Tree, Random Forest, and Logistic Regression
classifiers on the student dataset, selects the best-performing model based
on held-out accuracy, and persists it (plus preprocessing objects) with
joblib for use at prediction time.

Run:
    python train_model.py
"""

import json
import logging
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR.parent.parent / "datasets" / "student_learning_data.csv"
ARTIFACT_DIR = BASE_DIR / "artifacts"
ARTIFACT_DIR.mkdir(exist_ok=True)

NUMERIC_FEATURES = [
    "age", "year", "cgpa", "programming_skills", "communication_skills",
    "problem_solving", "python", "sql", "statistics", "ml_knowledge",
    "dl_knowledge", "projects_completed", "internship_experience",
    "daily_study_hours", "current_skill_score", "job_readiness_score",
]
CATEGORICAL_FEATURES = ["department", "learning_style", "preferred_domain"]
TARGET = "learning_level"


class LearningLevelModelTrainer:
    """Encapsulates dataset loading, preprocessing, model comparison,
    and artifact persistence for the learning-level classifier."""

    def __init__(self, data_path: Path = DATA_PATH):
        self.data_path = data_path
        self.scaler = StandardScaler()
        self.label_encoders: dict[str, LabelEncoder] = {}
        self.target_encoder = LabelEncoder()
        self.models = {
            "decision_tree": DecisionTreeClassifier(max_depth=8, random_state=42),
            "random_forest": RandomForestClassifier(
                n_estimators=200, max_depth=10, random_state=42
            ),
            "logistic_regression": LogisticRegression(max_iter=2000),
        }
        self.results: dict[str, dict] = {}
        self.best_model_name: str | None = None
        self.best_model = None

    def load_data(self) -> pd.DataFrame:
        if not self.data_path.exists():
            raise FileNotFoundError(
                f"Dataset not found at {self.data_path}. "
                "Run datasets/generate_dataset.py first."
            )
        df = pd.read_csv(self.data_path)
        logger.info("Loaded dataset with %d rows", len(df))
        return df

    def preprocess(self, df: pd.DataFrame):
        df = df.copy()

        for col in CATEGORICAL_FEATURES:
            le = LabelEncoder()
            df[col] = le.fit_transform(df[col])
            self.label_encoders[col] = le

        X = df[NUMERIC_FEATURES + CATEGORICAL_FEATURES]
        y = self.target_encoder.fit_transform(df[TARGET])

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42, stratify=y
        )

        X_train_scaled = self.scaler.fit_transform(X_train)
        X_test_scaled = self.scaler.transform(X_test)

        return X_train_scaled, X_test_scaled, y_train, y_test

    def train_and_compare(self):
        df = self.load_data()
        X_train, X_test, y_train, y_test = self.preprocess(df)

        for name, model in self.models.items():
            model.fit(X_train, y_train)
            preds = model.predict(X_test)
            acc = accuracy_score(y_test, preds)
            report = classification_report(
                y_test, preds, target_names=self.target_encoder.classes_,
                output_dict=True, zero_division=0,
            )
            self.results[name] = {"accuracy": round(acc, 4), "report": report}
            logger.info("%s accuracy: %.4f", name, acc)

        self.best_model_name = max(self.results, key=lambda k: self.results[k]["accuracy"])
        self.best_model = self.models[self.best_model_name]
        logger.info(
            "Best model: %s (accuracy=%.4f)",
            self.best_model_name, self.results[self.best_model_name]["accuracy"],
        )

    def save_artifacts(self):
        joblib.dump(self.best_model, ARTIFACT_DIR / "best_model.joblib")
        joblib.dump(self.scaler, ARTIFACT_DIR / "scaler.joblib")
        joblib.dump(self.label_encoders, ARTIFACT_DIR / "label_encoders.joblib")
        joblib.dump(self.target_encoder, ARTIFACT_DIR / "target_encoder.joblib")

        metadata = {
            "best_model": self.best_model_name,
            "numeric_features": NUMERIC_FEATURES,
            "categorical_features": CATEGORICAL_FEATURES,
            "model_comparison": {
                name: res["accuracy"] for name, res in self.results.items()
            },
            "classes": list(self.target_encoder.classes_),
        }
        with open(ARTIFACT_DIR / "metadata.json", "w") as f:
            json.dump(metadata, f, indent=2)

        logger.info("Artifacts saved to %s", ARTIFACT_DIR)


def main():
    trainer = LearningLevelModelTrainer()
    trainer.train_and_compare()
    trainer.save_artifacts()


if __name__ == "__main__":
    main()
