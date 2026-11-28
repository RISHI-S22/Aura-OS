import json
from typing import Any, Dict, List, Optional
from core.model_router.router import model_router

class DesktopActionPlanner:
    """Selects universal OS UI actions dynamically from multimodal screenshots, UIA, and Set-of-Marks."""

    SYSTEM_PROMPT = (
        "You are an autonomous desktop control module. Given a goal, grounded Set-of-Marks "
        "elements (UIA controls + OCR regions), optional annotated screenshot, and prior step feedback, "
        "return valid JSON with keys: 'action' ('launch_app' | 'click_control' | 'click_mark' | "
        "'type_text' | 'hotkey' | 'done'), 'target_name', optional 'mark_id' (int), and optional 'text'. "
        "If previous_feedback reports no UI change, choose a different control, mark_id, or hotkey."
    )

    def decide_next_action(
        self,
        goal: str,
        controls: List[Dict[str, Any]],
        ocr_blocks: List[Dict[str, Any]],
        grounded_marks: Optional[List[Dict[str, Any]]] = None,
        annotated_image_b64: Optional[str] = None,
        previous_feedback: Optional[str] = None,
    ) -> Dict[str, Any]:
        if not controls and not ocr_blocks and not annotated_image_b64:
            lowered = goal.lower()
            if lowered.startswith(("open ", "launch ", "start ")):
                app_name = goal.split(maxsplit=1)[1].strip()
                return {"action": "launch_app", "target_name": app_name}
            return {"action": "done", "reason": "No actionable UI elements detected"}

        payload_text = json.dumps({
            "goal": goal,
            "grounded_marks": (grounded_marks or [])[:25],
            "controls": controls[:20],
            "ocr_blocks": ocr_blocks[:15],
            "previous_feedback": previous_feedback,
        })

        user_content: Any = payload_text
        if annotated_image_b64:
            user_content = [
                {"type": "text", "text": payload_text},
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/png;base64,{annotated_image_b64}"},
                },
            ]

        messages = [
            {"role": "system", "content": self.SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ]
        try:
            resp = model_router.completion(
                messages=messages,
                response_format={"type": "json_object"},
            )
            return json.loads(resp.choices[0].message.content)
        except Exception:
            if controls:
                first = controls[0]
                act = "type_text" if first.get("control_type") in ("Edit", "Document") else "click_control"
                return {"action": act, "target_name": first.get("name", "")}
            if grounded_marks:
                return {"action": "click_mark", "mark_id": grounded_marks[0]["mark_id"]}
            return {"action": "done", "reason": "Fallback completion"}
