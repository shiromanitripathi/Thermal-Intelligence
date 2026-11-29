from unittest.mock import patch

from fastapi.testclient import TestClient

from backend import main as api_main
from backend.main import app
from ml.predictor import predictor


client = TestClient(app)


def test_predict_mock_success():
    with patch.object(predictor, "model", None):
        response = client.post(
            "/api/predict",
            json={
                "event_id": "EVT_TEST_001",
                "features": {},
            },
        )

    assert response.status_code == 200

    data = response.json()

    assert data["classification"] == "MODEL_NOT_AVAILABLE"
    assert data["model_score"] is None
    assert data["is_mock"] is True
    assert data["model_version"] == "unavailable"
    assert isinstance(data["evidence"], list)


def test_predict_real_model_success():
    if not predictor.is_model_loaded:
        import pytest

        pytest.skip(
            "Final model artifact is not available locally."
        )

    features = {
        name: 1.0
        for name in predictor.feature_names
    }

    response = client.post(
        "/api/predict",
        json={
            "event_id": "EVT_TEST_REAL",
            "features": features,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["classification"] != "MODEL_NOT_AVAILABLE"
    assert data["is_mock"] is False


def test_predict_missing_event_id():
    response = client.post(
        "/api/predict",
        json={
            "features": {},
        },
    )

    assert response.status_code == 422


def test_predict_missing_features():
    response = client.post(
        "/api/predict",
        json={
            "event_id": "EVT_TEST_MISSING_FEATURES",
        },
    )

    assert response.status_code == 422


def test_predict_invalid_features():
    response = client.post(
        "/api/predict",
        json={
            "event_id": "EVT_TEST_001",
            "features": "invalid",
        },
    )

    assert response.status_code == 422


def test_predictor_failure_returns_clean_500(monkeypatch):
    def failing_predict(_input_data):
        raise RuntimeError("simulated predictor failure")

    monkeypatch.setattr(
        api_main,
        "predict",
        failing_predict,
    )

    response = client.post(
        "/api/predict",
        json={
            "event_id": "EVT_TEST_FAILURE",
            "features": {},
        },
    )

    assert response.status_code == 500
    assert response.json() == {
        "detail": "Prediction service failed"
    }
