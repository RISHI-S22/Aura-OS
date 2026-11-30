import asyncio
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from agents.browser.browser_agent import BrowserAgent
from aura.api.main import app

client = TestClient(app)

def test_browser_agent_extracts_url_and_tracks_aria_state_delta():
    agent = BrowserAgent(max_steps=2)

    inspect_payload = {
        "status": "success",
        "url": "https://example.com",
        "interactive_elements": [{"role": "link", "name": "More information..."}],
    }
    after_click_payload = {
        "status": "success",
        "url": "https://www.iana.org/help/example-domains",
        "interactive_elements": [{"role": "link", "name": "RFC 2606"}],
    }

    with patch.object(
        agent.browser_primitive,
        "execute_browser_action",
        new=AsyncMock(side_effect=[inspect_payload, after_click_payload, after_click_payload]),
    ):
        res = asyncio.run(
            agent.run({
                "id": "b_reflex_1",
                "title": "Open https://example.com and click More information",
                "live_os": True,
            })
        )
        assert res["status"] == "success"
        assert res["url"] == "https://www.iana.org/help/example-domains"
        assert res["execution_trace"][0]["state_changed"] is True
        assert res["execution_trace"][1]["state_changed"] is False

def test_browser_close_endpoint():
    resp = client.post("/api/v1/browser/close")
    assert resp.status_code == 200
    assert resp.json()["status"] == "closed"
