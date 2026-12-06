import asyncio
import os
from fastapi.testclient import TestClient
from agents.coding.coder_agent import CoderAgent
from aura.api.main import app

client = TestClient(app)

def test_coder_agent_writes_and_runs_workspace_script():
    agent = CoderAgent()
    res = asyncio.run(agent.run({"id": "code_1", "title": "Print hello from Aura", "live_os": True}))
    assert res["status"] == "success"
    assert os.path.exists(res["file_path"])
    assert res["execution"]["executed"] is True
    assert res["execution"]["returncode"] == 0

def test_latest_vision_endpoint_returns_valid_json():
    resp = client.get("/api/v1/vision/latest")
    assert resp.status_code == 200
    assert "available" in resp.json()
