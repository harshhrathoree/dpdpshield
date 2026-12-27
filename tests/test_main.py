"""Checks the web addresses by sending requests to the app, without a real server."""

from fastapi.testclient import TestClient

from shield.main import app

client = TestClient(app)


def test_health_says_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
