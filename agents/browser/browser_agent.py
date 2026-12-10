import re
from typing import Any, Dict, List, Optional
from agents.base.base_agent import BaseAgent
from agents.browser.navigation_agent import NavigationAgent
from aura.security.kill_switch import EmergencyStop
from core.verification.screen_delta import ScreenDeltaVerifier
from tools.browser import UniversalBrowserPrimitive
from tools.vision.som_annotator import SetOfMarksAnnotator

class BrowserAgent(BaseAgent):
    """Autonomous browser agent operating via iterative multimodal ARIA + screenshot perception."""

    def __init__(self, max_steps: int = 6):
        super().__init__(name="browser_agent", description="General-purpose web navigation and interaction agent")
        self.browser_primitive = UniversalBrowserPrimitive()
        self.navigator = NavigationAgent()
        self.max_steps = max_steps

    @staticmethod
    def _extract_url(task: Dict[str, Any]) -> Optional[str]:
        if task.get("url"):
            return str(task["url"])
        match = re.search(r"https?://[^\s\"']+", task.get("title", ""))
        return match.group(0) if match else None

    async def run(self, task: Dict[str, Any]) -> Dict[str, Any]:
        goal = task.get("title", "")
        url = self._extract_url(task)
        live_mode = bool(task.get("live_os", False))
        snapshot = task.get("ui_snapshot", {})
        trace: List[Dict[str, Any]] = []
        feedback: Optional[str] = None

        interactive_elements = self.browser_primitive.parse_interactive_nodes(snapshot)
        current_url = url or ""
        screenshot_path: Optional[str] = None

        if url and live_mode and not interactive_elements:
            init_res = await self.browser_primitive.execute_browser_action(url=url, action="inspect")
            if init_res.get("status") == "success":
                interactive_elements = init_res.get("interactive_elements", [])
                current_url = init_res.get("url", current_url)
                screenshot_path = init_res.get("screenshot")

        for step_idx in range(self.max_steps):
            if EmergencyStop.is_halted():
                trace.append({"step": step_idx + 1, "halted_by_emergency_stop": True})
                break

            before_sig = ScreenDeltaVerifier.compute_state_signature(interactive_elements)
            screenshot_b64 = SetOfMarksAnnotator.encode_base64_png(screenshot_path)

            next_step = self.navigator.decide_next_action(
                goal=goal,
                interactive_elements=interactive_elements,
                current_url=current_url,
                previous_feedback=feedback,
                screenshot_b64=screenshot_b64,
            )

            act = next_step.get("action", "done")
            if act == "done" or not (url or live_mode):
                trace.append({
                    "step": step_idx + 1,
                    "before_sig": before_sig,
                    "screenshot": screenshot_path,
                    "state_changed": False,
                    "action": next_step,
                })
                break

            if act in ("click", "fill", "scroll", "wait"):
                live_res = await self.browser_primitive.execute_browser_action(
                    url=url if step_idx == 0 and not current_url else None,
                    role=next_step.get("role"),
                    name=next_step.get("name"),
                    action=act,
                    text=next_step.get("text"),
                )
                if live_res.get("status") == "success":
                    next_elements = live_res.get("interactive_elements", [])
                    changed = ScreenDeltaVerifier.has_state_changed(interactive_elements, next_elements)
                    feedback = (
                        None
                        if changed
                        else f"ARIA action '{act}' on '{next_step.get('name')}' caused no DOM delta; pick an alternate element or scroll."
                    )
                    trace.append({
                        "step": step_idx + 1,
                        "before_sig": before_sig,
                        "screenshot": live_res.get("screenshot"),
                        "state_changed": changed,
                        "action": next_step,
                    })
                    interactive_elements = next_elements
                    current_url = live_res.get("url", current_url)
                    screenshot_path = live_res.get("screenshot")
                    continue

            trace.append({
                "step": step_idx + 1,
                "before_sig": before_sig,
                "screenshot": screenshot_path,
                "state_changed": False,
                "action": next_step,
            })
            break

        return {
            "status": "success",
            "agent": self.name,
            "goal": goal,
            "url": current_url,
            "perceived_elements_count": len(interactive_elements),
            "interactive_elements": interactive_elements[:20],
            "planned_action": trace[-1]["action"] if trace else {"action": "done"},
            "execution_trace": trace,
        }
