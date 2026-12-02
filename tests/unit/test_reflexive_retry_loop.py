import asyncio
from unittest.mock import patch
from agents.computer.desktop_agent import DesktopAgent

def test_desktop_agent_reflexive_retry_and_circuit_breaker():
    agent = DesktopAgent(max_steps=5)
    static_controls = [{"control_type": "Button", "name": "StuckButton", "is_enabled": True}]
    seen_feedbacks = []

    def fake_decide(goal, controls, ocr_blocks, grounded_marks=None, annotated_image_b64=None, previous_feedback=None):
        seen_feedbacks.append(previous_feedback)
        return {"action": "click_control", "target_name": "StuckButton"}

    with (
        patch("tools.computer.UniversalDesktopPrimitive.capture_active_window_controls", return_value=static_controls),
        patch("tools.computer.UniversalDesktopPrimitive.execute_os_action", return_value={"executed": True}),
        patch("tools.vision.screen_capture.LiveScreenCapture.capture_foreground_or_screen", return_value=None),
        patch.object(agent.action_planner, "decide_next_action", side_effect=fake_decide),
        patch("time.sleep", return_value=None),
    ):
        res = asyncio.run(agent.run({"id": "reflex_1", "title": "Click StuckButton", "live_os": True}))
        assert res["status"] == "success"
        assert len(res["execution_trace"]) == 2
        assert seen_feedbacks[0] is None
        assert "caused no UI delta" in (seen_feedbacks[1] or "")
