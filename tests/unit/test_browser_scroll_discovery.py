import asyncio
from unittest.mock import AsyncMock, patch
from agents.browser.browser_agent import BrowserAgent

def test_browser_agent_discovers_new_elements_after_scroll():
    agent = BrowserAgent(max_steps=3)

    initial_view = {
        "status": "success",
        "url": "https://example.com",
        "screenshot": None,
        "interactive_elements": [{"role": "button", "name": "Header Menu"}],
    }
    after_scroll_view = {
        "status": "success",
        "url": "https://example.com",
        "screenshot": None,
        "interactive_elements": [
            {"role": "button", "name": "Header Menu"},
            {"role": "link", "name": "Checkout"},
        ],
    }

    decisions = [
        {"action": "scroll", "text": "down"},
        {"action": "done", "reason": "Checkout link now visible"},
    ]

    with (
        patch.object(
            agent.browser_primitive,
            "execute_browser_action",
            new=AsyncMock(side_effect=[initial_view, after_scroll_view]),
        ),
        patch.object(agent.navigator, "decide_next_action", side_effect=decisions),
    ):
        res = asyncio.run(
            agent.run({
                "id": "scroll_1",
                "title": "Scroll down on https://example.com to find Checkout",
                "live_os": True,
            })
        )
        assert res["status"] == "success"
        assert res["execution_trace"][0]["action"]["action"] == "scroll"
        assert res["execution_trace"][0]["state_changed"] is True
        assert any(el["name"] == "Checkout" for el in res["interactive_elements"])
