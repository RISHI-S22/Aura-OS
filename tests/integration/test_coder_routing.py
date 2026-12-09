from fastapi.testclient import TestClient
from aura.api.main import app

client = TestClient(app)

def test_capabilities_lists_coder_agent_and_command_routes():
    caps = client.get("/api/v1/capabilities").json()
    assert "coding_agent" in caps["agents"]

    resp = client.post(
        "/api/v1/commands",
        json={"command": "Write a Python script to sort a list", "live_mode": False},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "completed"
