from fastapi.testclient import TestClient

from app.main import app


def test_flow_through_the_api(session):
    client = TestClient(app)
    assert client.get("/healthz").json()["mode"] == "replay"
    assert len(client.get("/api/claims").json()) == 8
    assert client.post("/api/claims/CLM-1001/review", json={"decision": "approved"}).status_code == 409
    body = client.post("/api/claims/CLM-1001/process").json()
    assert body["status"] == "ready"
    body = client.post("/api/claims/CLM-1001/review", json={"decision": "approved", "note": "ok"}).json()
    assert body["status"] == "approved" and body["reviews"][0]["note"] == "ok"
    assert client.get("/").status_code == 200
    assert client.get("/claims/CLM-1002").status_code == 200
    assert client.get("/about").status_code == 200
