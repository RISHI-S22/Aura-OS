import os
import tempfile
from unittest.mock import patch
from PIL import Image
from agents.computer.action_planner import DesktopActionPlanner
from tools.vision.som_annotator import SetOfMarksAnnotator

def test_som_annotator_draws_markers_and_encodes_base64():
    fd, raw_png = tempfile.mkstemp(suffix=".png")
    os.close(fd)
    som_png = None
    try:
        Image.new("RGB", (200, 150), color=(30, 30, 30)).save(raw_png)
        marks = [{"mark_id": 1, "bbox": [20, 30, 60, 25]}]
        som_png = SetOfMarksAnnotator.annotate_image(raw_png, marks)
        assert som_png is not None and os.path.exists(som_png)
        b64 = SetOfMarksAnnotator.encode_base64_png(som_png)
        assert isinstance(b64, str) and len(b64) > 50
    finally:
        for p in (raw_png, som_png):
            if p and os.path.exists(p):
                os.remove(p)

def test_action_planner_attaches_multimodal_image_and_feedback():
    planner = DesktopActionPlanner()
    captured_messages = []

    def fake_completion(**kwargs):
        captured_messages.extend(kwargs["messages"])
        return type(
            "Resp",
            (),
            {
                "choices": [
                    type(
                        "Choice",
                        (),
                        {"message": type("Msg", (), {"content": "{\"action\": \"click_mark\", \"mark_id\": 1}"})()},
                    )()
                ]
            },
        )()

    with patch("core.model_router.router.model_router.completion", side_effect=fake_completion):
        decision = planner.decide_next_action(
            goal="Select brush tool",
            controls=[],
            ocr_blocks=[],
            grounded_marks=[{"mark_id": 1, "bbox": [10, 10, 20, 20]}],
            annotated_image_b64="ZmFrZV9iNjQ=",
            previous_feedback="Previous click had no state delta",
        )
        assert decision["action"] == "click_mark"
        user_msg = captured_messages[1]["content"]
        assert isinstance(user_msg, list)
        assert user_msg[1]["type"] == "image_url"
