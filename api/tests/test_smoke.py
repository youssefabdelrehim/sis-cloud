from app import app


def test_health():
    r = app.test_client().get("/api/health")
    assert r.status_code == 200
    assert r.get_json()["status"] == "ok"


def test_waiting_room_gives_token():
    body = app.test_client().post("/api/queue", json={}).get_json()
    assert len(body["token"]) == 32
    assert body["admitted"] is True   # no Redis in CI -> waiting room is off
