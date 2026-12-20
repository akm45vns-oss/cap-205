"""
Phase 5 OULAD Risk Prediction, Feature Validation, Role Access,
and Live Student Learning Support Tests.
"""

import joblib
import numpy as np
import pytest
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from app.ml.risk_predictor import (
    FEATURE_COLUMNS,
    ModelArtifactNotFoundError,
    categorize_risk,
    clear_model_cache,
    predict_oulad_risk,
    validate_oulad_features,
)
from app.models.course import Course, Enrollment, Topic
from app.models.quiz import StudentMastery
from app.models.user import User
from app.utils.security import hash_password


def _seed_user(db_factory, name: str, email: str, password: str, role: str) -> User:
    with db_factory() as db:
        u = User(
            full_name=name,
            email=email,
            password_hash=hash_password(password),
            role=role,
            is_active=True,
        )
        db.add(u)
        db.commit()
        db.refresh(u)
        return u


def _login(client, email: str, password: str) -> str:
    client.cookies.clear()
    resp = client.post("/api/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return client.cookies.get("csrf_token")


def test_oulad_feature_validation_and_missing_handling():
    """Validates 7 OULAD features, preserves NaN for missing score/activity, rejects bad inputs."""
    valid_df = validate_oulad_features(
        {
            "total_vle_clicks_60d": 120,
            "active_vle_days_60d": 15,
            "avg_daily_clicks_60d": 8.0,
            "days_since_last_activity_60d": None,
            "assessments_submitted_60d": 0,
            "avg_assessment_score_60d": None,
            "assessments_missed_due_60d": 2,
        }
    )
    assert list(valid_df.columns) == FEATURE_COLUMNS
    assert np.isnan(valid_df.loc[0, "avg_assessment_score_60d"])
    assert np.isnan(valid_df.loc[0, "days_since_last_activity_60d"])

    with pytest.raises(ValueError):
        validate_oulad_features({"total_vle_clicks_60d": 10})

    with pytest.raises(ValueError):
        validate_oulad_features(
            {
                "total_vle_clicks_60d": -5,
                "active_vle_days_60d": 1,
                "avg_daily_clicks_60d": 1.0,
                "days_since_last_activity_60d": 5,
                "assessments_submitted_60d": 1,
                "avg_assessment_score_60d": 75.0,
                "assessments_missed_due_60d": 0,
            }
        )

    with pytest.raises(ValueError):
        validate_oulad_features(
            {
                "total_vle_clicks_60d": 10,
                "active_vle_days_60d": 1,
                "avg_daily_clicks_60d": 10.0,
                "days_since_last_activity_60d": 5,
                "assessments_submitted_60d": 1,
                "avg_assessment_score_60d": 150.0,
                "assessments_missed_due_60d": 0,
            }
        )


def test_risk_category_thresholds():
    """Verify illustrative risk thresholds (<0.40 Low, 0.40-0.69 Moderate, >=0.70 High)."""
    assert categorize_risk(0.0) == "Low Risk"
    assert categorize_risk(0.3999) == "Low Risk"
    assert categorize_risk(0.40) == "Moderate Risk"
    assert categorize_risk(0.6999) == "Moderate Risk"
    assert categorize_risk(0.70) == "High Risk"
    assert categorize_risk(0.99) == "High Risk"


def test_model_loading_prediction_and_missing_artifact(tmp_path):
    """Test missing model raises ModelArtifactNotFoundError and valid bundle predicts cleanly."""
    clear_model_cache()
    missing_path = tmp_path / "does_not_exist.joblib"
    with pytest.raises(ModelArtifactNotFoundError):
        predict_oulad_risk(
            {
                "total_vle_clicks_60d": 10,
                "active_vle_days_60d": 2,
                "avg_daily_clicks_60d": 5.0,
                "days_since_last_activity_60d": 10,
                "assessments_submitted_60d": 1,
                "avg_assessment_score_60d": 65.0,
                "assessments_missed_due_60d": 0,
            },
            model_path=missing_path,
        )

    # Create a tiny valid pipeline artifact in tmp_path to test inference mechanics
    import pandas as pd

    X_dummy = pd.DataFrame(
        [
            [500, 30, 16.6, 2, 3, 85.0, 0],
            [20, 2, 10.0, 45, 0, np.nan, 2],
            [400, 25, 16.0, 5, 2, 78.0, 0],
            [10, 1, 10.0, 50, 0, np.nan, 3],
        ],
        columns=FEATURE_COLUMNS,
    )
    y_dummy = np.array([0, 1, 0, 1])
    pipe = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("classifier", LogisticRegression(random_state=42)),
        ]
    )
    pipe.fit(X_dummy, y_dummy)
    artifact_path = tmp_path / "test_model.joblib"
    joblib.dump({"model_name": "Test LR", "pipeline": pipe}, artifact_path)

    res = predict_oulad_risk(
        {
            "total_vle_clicks_60d": 15,
            "active_vle_days_60d": 2,
            "avg_daily_clicks_60d": 7.5,
            "days_since_last_activity_60d": 40,
            "assessments_submitted_60d": 0,
            "avg_assessment_score_60d": None,
            "assessments_missed_due_60d": 2,
        },
        model_path=artifact_path,
    )
    assert 0.0 <= res["risk_probability"] <= 1.0
    assert res["risk_category"] in ("Low Risk", "Moderate Risk", "High Risk")
    clear_model_cache()


def test_teacher_risk_endpoints_rbac_and_live_support_indicators(
    client, test_db_session_factory, monkeypatch, tmp_path
):
    """
    Tests:
    - Students get 403 on teacher risk endpoints
    - Live support returns 'Insufficient data' for < 3 attempts and 'Needs Support' for low mastery
    - Missing model returns 503 cleanly on /api/teacher/oulad-predict
    """
    teacher = _seed_user(test_db_session_factory, "Teacher", "t@als.test", "Pass123", "teacher")
    s_new = _seed_user(test_db_session_factory, "New Student", "snew@als.test", "Pass123", "student")
    s_weak = _seed_user(test_db_session_factory, "Weak Student", "sweak@als.test", "Pass123", "student")

    with test_db_session_factory() as db:
        c = Course(title="ML Course", description="Intro", teacher_id=teacher.id)
        db.add(c)
        db.commit()
        db.refresh(c)
        t = Topic(course_id=c.id, title="Regression", description="Linear")
        db.add(t)
        db.commit()
        db.refresh(t)
        db.add_all(
            [
                Enrollment(student_id=s_new.id, course_id=c.id, status="approved"),
                Enrollment(student_id=s_weak.id, course_id=c.id, status="approved"),
                StudentMastery(
                    student_id=s_new.id,
                    topic_id=t.id,
                    mastery_probability=0.20,
                    total_attempts=1,
                    correct_attempts=0,
                ),
                StudentMastery(
                    student_id=s_weak.id,
                    topic_id=t.id,
                    mastery_probability=0.12,
                    total_attempts=5,
                    correct_attempts=0,
                ),
            ]
        )
        db.commit()

    # Student blocked from teacher risk endpoints
    csrf_s = _login(client, "snew@als.test", "Pass123")
    assert client.get("/api/teacher/risk-overview").status_code == 403
    assert (
        client.post(
            "/api/teacher/oulad-predict",
            json={},
            headers={"X-CSRF-Token": csrf_s},
        ).status_code
        == 403
    )

    # Teacher accesses live support indicators
    csrf_t = _login(client, "t@als.test", "Pass123")
    overview = client.get("/api/teacher/risk-overview")
    assert overview.status_code == 200
    support_rows = {row["student_email"]: row for row in overview.json()["live_support"]}
    assert support_rows["snew@als.test"]["support_status"] == "Insufficient data"
    assert support_rows["sweak@als.test"]["support_status"] == "Needs Support"
    assert len(support_rows["sweak@als.test"]["recommended_remedial_topics"]) == 1

    # Missing model handling via monkeypatched DEFAULT_MODEL_PATH
    from app.ml import risk_predictor

    clear_model_cache()
    monkeypatch.setattr(risk_predictor, "DEFAULT_MODEL_PATH", tmp_path / "missing.joblib")
    pred_missing = client.post(
        "/api/teacher/oulad-predict",
        json={
            "total_vle_clicks_60d": 100,
            "active_vle_days_60d": 10,
            "avg_daily_clicks_60d": 10.0,
            "days_since_last_activity_60d": 5,
            "assessments_submitted_60d": 1,
            "avg_assessment_score_60d": 70.0,
            "assessments_missed_due_60d": 0,
        },
        headers={"X-CSRF-Token": csrf_t},
    )
    assert pred_missing.status_code == 503


def test_bundled_oulad_artifact_prediction(client, test_db_session_factory):
    """Verify the real trained OULAD Joblib model artifact predicts valid risk outputs."""
    clear_model_cache()

    _seed_user(test_db_session_factory, "Teacher", "t_real@als.test", "Pass123", "teacher")
    csrf = _login(client, "t_real@als.test", "Pass123")
    resp = client.post(
        "/api/teacher/oulad-predict",
        json={
            "total_vle_clicks_60d": 420,
            "active_vle_days_60d": 22,
            "avg_daily_clicks_60d": 19.1,
            "days_since_last_activity_60d": 3,
            "assessments_submitted_60d": 2,
            "avg_assessment_score_60d": 78.5,
            "assessments_missed_due_60d": 0,
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["model_name"] == "Random Forest"
    assert data["risk_probability"] == pytest.approx(0.3109, abs=0.0001)
    assert data["risk_category"] == "Low Risk"

    overview = client.get("/api/teacher/risk-overview")
    assert overview.status_code == 200
    assert overview.json()["model_available"] is True
