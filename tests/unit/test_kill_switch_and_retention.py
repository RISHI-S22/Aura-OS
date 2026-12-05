import asyncio
import os
import tempfile
from fastapi.testclient import TestClient
from agents.computer.desktop_agent import DesktopAgent
from aura.api.main import app
from aura.security.kill_switch import EmergencyStop
from tools.vision.screen_capture import LiveScreenCapture

client = TestClient(app)

def test_emergency_stop_halts_desktop_agent_immediately():
    try:
        stop_resp = client.post("/api/v1/emergency-stop")
        assert stop_resp.status_code == 200
        assert EmergencyStop.is_halted() is True

        agent = DesktopAgent(max_steps=3)
        res = asyncio.run(agent.run({"id": "halt_1", "title": "Open Notepad"}))
        assert res["execution_trace"][0]["halted_by_emergency_stop"] is True
    finally:
        reset_resp = client.post("/api/v1/emergency-reset")
        assert reset_resp.status_code == 200
        assert EmergencyStop.is_halted() is False

def test_prune_old_captures_keeps_latest_n():
    with tempfile.TemporaryDirectory() as tmpdir:
        for i in range(5):
            p = os.path.join(tmpdir, f"frame_{i}.png")
            with open(p, "wb") as f:
                f.write(b"png")
            os.utime(p, (1000 + i, 1000 + i))

        LiveScreenCapture.prune_old_captures(output_dir=tmpdir, keep_latest=2)
        remaining = sorted(os.listdir(tmpdir))
        assert remaining == ["frame_3.png", "frame_4.png"]
