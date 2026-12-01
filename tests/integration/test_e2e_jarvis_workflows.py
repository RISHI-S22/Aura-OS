from fastapi.testclient import TestClient
from aura.api.main import app

client = TestClient(app)

def test_e2e_multi_domain_desktop_web_and_gated_workflows():
    # 1. Arbitrary desktop app launch & execution trace
    os_resp = client.post(
        "/api/v1/commands",
        json={"command": "Open Paint and draw a diagram", "live_mode": False},
    )
    assert os_resp.status_code == 200
    assert os_resp.json()["status"] == "completed"

    # 2. Arbitrary web navigation routing
    web_resp = client.post(
        "/api/v1/commands",
        json={"command": "Browse website https://leetcode.com/problemset", "live_mode": False},
    )
    assert web_resp.status_code == 200
    assert web_resp.json()["status"] == "completed"

    # 3. Gated external messaging pause -> human approval -> resume
    msg_resp = client.post(
        "/api/v1/commands",
        json={"command": "Send a message to Nihal on WhatsApp", "live_mode": False},
    )
    assert msg_resp.status_code == 200
    body = msg_resp.json()
    assert body["status"] == "pending_approval"

    resume_resp = client.post(f"/api/v1/sessions/{body['session_id']}/resume")
    assert resume_resp.status_code == 200
    assert resume_resp.json()["status"] == "completed"
