from fastapi.testclient import TestClient

from api.app import app


def test_api_accepts_loopback_clients():
    response = TestClient(app, client=("127.0.0.1", 50000)).get("/openapi.json")

    assert response.status_code == 200


def test_api_rejects_non_loopback_clients():
    response = TestClient(app, client=("10.180.185.200", 50000)).get(
        "/openapi.json"
    )

    assert response.status_code == 403
    assert response.json() == {
        "detail": "A API aceita somente conexões locais."
    }
