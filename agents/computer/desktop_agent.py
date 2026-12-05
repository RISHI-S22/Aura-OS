from aura.security.kill_switch import EmergencyStop
import time
from typing import Any, Dict, List, Optional
from agents.base.base_agent import BaseAgent
from agents.computer.action_planner import DesktopActionPlanner
from agents.computer.screen_analyzer import ScreenAnalyzer
from core.verification.screen_delta import ScreenDeltaVerifier
from tools.computer import UniversalDesktopPrimitive
from tools.vision.screen_capture import LiveScreenCapture
from tools.vision.som_annotator import SetOfMarksAnnotator
from tools.vision.som_grounding import SetOfMarksGrounder

class DesktopAgent(BaseAgent):
    """Autonomous desktop agent operating arbitrary Windows apps via multi-step multimodal UIA + OCR + SoM."""

    def __init__(self, max_steps: int = 6):
        super().__init__(name="desktop_agent", description="General-purpose Windows OS application controller")
        self.analyzer = ScreenAnalyzer()
        self.action_planner = DesktopActionPlanner()
        self.max_steps = max_steps

    async def run(self, task: Dict[str, Any]) -> Dict[str, Any]:
        goal = task.get("title", "")
        live_mode = bool(task.get("live_os", False))
        raw_controls = task.get("ui_controls")
        if raw_controls is None:
            raw_controls = UniversalDesktopPrimitive.capture_active_window_controls() if live_mode else []

        history: List[Dict[str, Any]] = []
        actionable: List[Dict[str, Any]] = []
        feedback: Optional[str] = None
        consecutive_no_change = 0

        for step_idx in range(self.max_steps):
            if EmergencyStop.is_halted():
                history.append({"step": step_idx + 1, "halted_by_emergency_stop": True})
                break
            screenshot_path = task.get("screenshot_path", "")
            if live_mode and not screenshot_path:
                screenshot_path = LiveScreenCapture.capture_foreground_or_screen() or ""

            perception = self.analyzer.analyze(raw_controls, screenshot_path=screenshot_path)
            actionable = perception["actionable_controls"]
            marks = SetOfMarksGrounder.build_grounded_elements(actionable, perception["ocr_blocks"])

            annotated_path = SetOfMarksAnnotator.annotate_image(screenshot_path, marks) if screenshot_path else None
            annotated_b64 = SetOfMarksAnnotator.encode_base64_png(annotated_path)
            before_sig = ScreenDeltaVerifier.compute_state_signature(actionable)

            decision = self.action_planner.decide_next_action(
                goal=goal,
                controls=actionable,
                ocr_blocks=perception["ocr_blocks"],
                grounded_marks=marks,
                annotated_image_b64=annotated_b64,
                previous_feedback=feedback,
            )
            coords = None
            if decision.get("mark_id") is not None:
                coords = SetOfMarksGrounder.resolve_mark_center(marks, int(decision["mark_id"]))

            act_result = UniversalDesktopPrimitive.execute_os_action(
                action=decision.get("action", "done"),
                target_name=decision.get("target_name", ""),
                text=decision.get("text"),
                coords=coords,
                dry_run=not live_mode,
            )

            if decision.get("action") == "done" or not live_mode:
                history.append({
                    "step": step_idx + 1,
                    "before_sig": before_sig,
                    "screenshot": annotated_path or screenshot_path or None,
                    "state_changed": False,
                    "decision": decision,
                    "actuation": act_result,
                })
                break

            settle_delay = 1.2 if decision.get("action") == "launch_app" else 0.45
            time.sleep(settle_delay)

            next_controls = UniversalDesktopPrimitive.capture_active_window_controls()
            next_actionable = self.analyzer.analyze(next_controls)["actionable_controls"]
            changed = ScreenDeltaVerifier.has_state_changed(actionable, next_actionable) or (
                decision.get("action") == "launch_app" and bool(act_result.get("executed"))
            )

            if changed:
                consecutive_no_change = 0
                feedback = None
            else:
                consecutive_no_change += 1
                feedback = (
                    f"Action '{decision.get('action')}' on '{decision.get('target_name')}' caused no UI delta "
                    f"(attempt {consecutive_no_change}); choose a different control, mark_id, or hotkey."
                )

            history.append({
                "step": step_idx + 1,
                "before_sig": before_sig,
                "screenshot": annotated_path or screenshot_path or None,
                "state_changed": changed,
                "decision": decision,
                "actuation": act_result,
            })

            if consecutive_no_change >= 2:
                break

            raw_controls = next_controls

        return {
            "status": "success",
            "agent": self.name,
            "goal": goal,
            "actionable_controls_count": len(actionable),
            "actionable_controls": actionable[:20],
            "execution_trace": history,
        }
