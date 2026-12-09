import json
import os
import subprocess
import sys
import time
from typing import Any, Dict
from agents.base.base_agent import BaseAgent
from core.model_router.router import model_router

class CoderAgent(BaseAgent):
    """Autonomous software engineering agent that writes and executes scripts in workspace/."""

    SYSTEM_PROMPT = (
        "You are an autonomous software engineering module. Given a coding or automation goal, "
        "return valid JSON with keys: 'filename' (e.g. 'solution.py'), 'code' (complete runnable Python code), "
        "and 'run' (bool, true if safe to execute immediately)."
    )

    def __init__(self):
        super().__init__(name="coding_agent", description="Generates and runs Python code and automation scripts")

    async def run(self, task: Dict[str, Any]) -> Dict[str, Any]:
        goal = task.get("title", "")
        live_mode = bool(task.get("live_os", False))
        os.makedirs("workspace/code", exist_ok=True)

        messages = [
            {"role": "system", "content": self.SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps({"goal": goal, "context": task.get("context", {})})},
        ]

        try:
            resp = model_router.completion(messages=messages, response_format={"type": "json_object"})
            spec = json.loads(resp.choices[0].message.content)
        except Exception:
            spec = {
                "filename": f"task_{int(time.time())}.py",
                "code": f"# Generated stub for: {goal}\nprint('Task ready: {goal}')\n",
                "run": True,
            }

        filename = os.path.basename(spec.get("filename") or f"task_{int(time.time())}.py")
        filepath = os.path.join("workspace/code", filename)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(spec.get("code", ""))

        exec_result: Dict[str, Any] = {"executed": False, "mode": "dry_run" if not live_mode else "skipped"}
        if live_mode and spec.get("run", True) and filepath.endswith(".py"):
            try:
                proc = subprocess.run(
                    [sys.executable, filepath],
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
                exec_result = {
                    "executed": True,
                    "returncode": proc.returncode,
                    "stdout": proc.stdout[:2000],
                    "stderr": proc.stderr[:2000],
                }
            except Exception as exc:
                exec_result = {"executed": False, "error": str(exc)}

        return {
            "status": "success",
            "agent": self.name,
            "goal": goal,
            "file_path": filepath,
            "execution": exec_result,
        }
