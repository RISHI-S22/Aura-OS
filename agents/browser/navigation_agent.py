import json
from typing import Any, Dict, List, Optional
from core.model_router.router import model_router

class NavigationAgent:
    """Selects universal ARIA and visual browser actions dynamically without site-specific selectors."""

    SYSTEM_PROMPT = (
        "You are an autonomous web navigation module. Given a goal, current URL, interactive ARIA "
        "elements (role + name), optional page screenshot, and previous_feedback, return valid JSON with keys: "
        "'action' ('click' | 'fill' | 'scroll' | 'wait' | 'done'), 'role', 'name', and optional 'text'. "
        "If target controls are off-screen or previous_feedback reports no DOM delta, use 'scroll' or pick another element."
    )

    def decide_next_action(
        self,
        goal: str,
        interactive_elements: Optional[List[Dict[str, Any]]] = None,
        current_url: str = "",
        previous_feedback: Optional[str] = None,
        elements: Optional[List[Dict[str, Any]]] = None,
        screenshot_b64: Optional[str] = None,
    ) -> Dict[str, Any]:
        nodes = interactive_elements if interactive_elements is not None else (elements or [])
        if not nodes and not screenshot_b64:
            return {"action": "done", "reason": "No interactive ARIA nodes available"}

        payload_text = json.dumps({
            "goal": goal,
            "current_url": current_url,
            "interactive_elements": nodes[:30],
            "previous_feedback": previous_feedback,
        })

        user_content: Any = payload_text
        if screenshot_b64:
            user_content = [
                {"type": "text", "text": payload_text},
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{screenshot_b64}"}},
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
            if nodes:
                first = nodes[0]
                act = "fill" if first.get("role") in ("textbox", "searchbox", "combobox") else "click"
                return {"action": act, "role": first.get("role", "button"), "name": first.get("name", "")}
            return {"action": "done", "reason": "Fallback completion"}
