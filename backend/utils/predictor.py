"""
predictor.py
------------
Loads the persisted best model + preprocessing artifacts and exposes a
simple predict() function used by the Flask API to classify a student's
learning level with a confidence score.
"""

from pathlib import Path

import joblib
import numpy as np

ARTIFACT_DIR = Path(__file__).resolve().parent.parent / "models" / "artifacts"


class LearningLevelPredictor:
    def __init__(self):
        self.model = joblib.load(ARTIFACT_DIR / "best_model.joblib")
        self.scaler = joblib.load(ARTIFACT_DIR / "scaler.joblib")
        self.label_encoders = joblib.load(ARTIFACT_DIR / "label_encoders.joblib")
        self.target_encoder = joblib.load(ARTIFACT_DIR / "target_encoder.joblib")

        import json
        with open(ARTIFACT_DIR / "metadata.json") as f:
            self.metadata = json.load(f)

        self.numeric_features = self.metadata["numeric_features"]
        self.categorical_features = self.metadata["categorical_features"]

    def _encode_categorical(self, field: str, value: str) -> int:
        le = self.label_encoders[field]
        if value not in le.classes_:
            # Unseen category at inference time -> fall back to most common class
            return 0
        return int(le.transform([value])[0])

    def predict(self, student: dict) -> dict:
        row = []
        for feat in self.numeric_features:
            row.append(float(student.get(feat, 0)))
        for feat in self.categorical_features:
            row.append(self._encode_categorical(feat, student.get(feat, "")))

        X = np.array(row).reshape(1, -1)
        X_scaled = self.scaler.transform(X)

        pred_encoded = self.model.predict(X_scaled)[0]
        proba = self.model.predict_proba(X_scaled)[0]
        confidence = float(np.max(proba))

        learning_level = self.target_encoder.inverse_transform([pred_encoded])[0]

        return {
            "learning_level": learning_level,
            "confidence": round(confidence, 4),
            "model_used": self.metadata["best_model"],
            "class_probabilities": {
                cls: round(float(p), 4)
                for cls, p in zip(self.target_encoder.classes_, proba)
            },
        }
