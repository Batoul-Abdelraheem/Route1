from fastapi.testclient import TestClient

import app.api as api


def test_api_key_required(monkeypatch):
    monkeypatch.setenv("API_KEY", "secret")
    monkeypatch.setenv("RATE_LIMIT_PER_MIN", "0")
    with TestClient(api.app) as client:
        assert client.post("/retrieve", json={"question": "كلية الطب"}).status_code == 401
        ok = client.post("/retrieve", json={"question": "كلية الطب"}, headers={"X-API-Key": "secret"})
        assert ok.status_code == 200


def test_rate_limit(monkeypatch):
    monkeypatch.delenv("API_KEY", raising=False)
    monkeypatch.setenv("RATE_LIMIT_PER_MIN", "2")
    api._hits.clear()
    with TestClient(api.app) as client:
        codes = [client.get("/stats").status_code for _ in range(4)]
    assert 429 in codes
