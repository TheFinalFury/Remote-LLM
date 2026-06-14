from fastapi.testclient import TestClient


def test_health(app_with_mock):
    client = TestClient(app_with_mock)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_health_ready(app_with_mock):
    client = TestClient(app_with_mock)
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json()["backend"] == "reachable"


def test_health_ready_unavailable(app_with_mock, mock_provider):
    mock_provider.ready = False
    client = TestClient(app_with_mock)
    response = client.get("/health/ready")
    assert response.status_code == 503


def test_chat_with_message(app_with_mock, mock_provider):
    client = TestClient(app_with_mock)
    response = client.post("/chat", json={"message": "Hello"})
    assert response.status_code == 200
    assert response.json()["response"] == "mock reply"
    assert mock_provider.last_messages == [{"role": "user", "content": "Hello"}]


def test_chat_with_messages(app_with_mock, mock_provider):
    client = TestClient(app_with_mock)
    payload = {
        "messages": [
            {"role": "system", "content": "You are helpful."},
            {"role": "user", "content": "Hi"},
        ]
    }
    response = client.post("/chat", json=payload)
    assert response.status_code == 200
    assert mock_provider.last_messages == payload["messages"]


def test_chat_requires_input(app_with_mock):
    client = TestClient(app_with_mock)
    response = client.post("/chat", json={})
    assert response.status_code == 422
