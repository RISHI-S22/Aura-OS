import json
from typing import Any, Dict, List, Optional
from core.model_router.router import model_router

class NavigationAgent:
    """Selects universal ARIA browser actions dynamically without site-specific selectors."""

    SYSTEM_PROMPT = (
        "You are an autonomous web navigation module. Given a goal, current URL, interactive ARIA "
        "elements (role + name), and optional previous_feedback, return valid JSON with keys: "
        "'action' ('click' | 'fill' | 'done'), 'role', 'name', and optional 'text'. "
        "If previous_feedback reports no DOM state change, pick a different element or return 'done'."
    )

    def decide_next_action(
        self,
        goal: str,
        interactive_elements: Optional[List[Dict[str, Any]]] = None,
        current_url: str = "",
        previous_feedback: Optional[str] = None,
        elements: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        nodes = interactive_elements if interactive_elements is not None else (elements or [])
        if not nodes:
            return {"action": "done", "reason": "No interactive ARIA nodes available"}

        messages = [
            {"role": "system", "content": self.SYSTEM_PROMPT},
            {
                "role": "user",
                "content": json.dumps({
                    "goal": goal,
                    "current_url": current_url,
                    "interactive_elements": nodes[:30],
                    "previous_feedback": previous_feedback,
                }),
            },
        ]
        try:
            resp = model_router.completion(
                messages=messages,
                response_format={"type": "json_object"},
            )
            return json.loads(resp.choices[0].message.content)
        except Exception:
            first = nodes[0]
            act = "fill" if first.get("role") in ("textbox", "searchbox", "combobox") else "click"
            return {"action": act, "role": first.get("role", "button"), "name": first.get("name", "")}
