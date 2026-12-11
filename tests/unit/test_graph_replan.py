import asyncio
from unittest.mock import AsyncMock, patch
from core.orchestration.graph import aura_graph

def test_aura_graph_replans_once_when_step_fails():
    initial_state = {
        "command": "Fetch remote resource",
        "intent": "web_task",
        "plan": [
            {
                "id": "fail_1",
                "title": "Failing primary step",
                "agent": "browser_agent",
                "dependencies": [],
                "requires_approval": False,
            }
        ],
        "current_step": 0,
        "artifacts": {},
        "approval_needed": False,
        "status": "planned",
        "replan_count": 0,
    }

    side_effects = [
        {"status": "error", "reason": "Timeout"},
        {"status": "success", "agent": "research_agent", "summary": "Recovered via fallback"},
    ]

    with patch("core.orchestration.dispatcher.dispatcher.dispatch", new=AsyncMock(side_effect=side_effects)):
        final = asyncio.run(aura_graph.ainvoke(initial_state))
        assert final["status"] == "completed"
        assert final["replan_count"] == 1
