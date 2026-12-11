from typing import Any, Dict, List, TypedDict
from core.orchestration.dispatcher import dispatcher
from core.planning.dependency_graph import DependencyGraph
from core.planning.task_planner import planner
from core.verification.action_checker import ActionChecker

class AuraState(TypedDict, total=False):
    command: str
    intent: str
    plan: List[Dict[str, Any]]
    current_step: int
    artifacts: Dict[str, Any]
    approval_needed: bool
    status: str
    error: Any
    replan_count: int

async def execute_node(state: AuraState) -> AuraState:
    plan = [dict(t) for t in state.get("plan", [])]
    artifacts = dict(state.get("artifacts", {}))
    start_idx = int(state.get("current_step", 0))
    replan_count = int(state.get("replan_count", 0))

    dag = DependencyGraph()
    for t in plan:
        dag.add_node(t["id"], t.get("dependencies", []))
    id_map = {t["id"]: t for t in plan}
    ordered = [id_map[tid] for tid in dag.topological_sort()]

    for idx in range(start_idx, len(ordered)):
        task = ordered[idx]
        if task.get("requires_approval"):
            return {
                **state,
                "plan": ordered,
                "current_step": idx,
                "artifacts": artifacts,
                "approval_needed": True,
                "status": "pending_approval",
            }

        task["context"] = {d: artifacts[d] for d in task.get("dependencies", []) if d in artifacts}
        res = await dispatcher.dispatch(task["agent"], task)
        verified = ActionChecker.verify_step(task, res)

        if not verified:
            is_unregistered = "not registered" in str(res.get("message", "")).lower()
            if replan_count < 1:
                recovery = planner.plan(f"Recover from failure on '{task['title']}': {res.get('message', res.get('reason', 'step failed'))}")
                recovery_tasks = [st.model_dump() for st in recovery.subtasks]
                if recovery_tasks:
                    recovery_tasks[0]["id"] = f"recover_{task['id']}"
                if is_unregistered:
                    return {
                        **state,
                        "plan": recovery_tasks or ordered,
                        "current_step": 0,
                        "artifacts": artifacts,
                        "approval_needed": False,
                        "status": "failed",
                        "error": res,
                        "replan_count": replan_count + 1,
                    }
                return await execute_node({
                    **state,
                    "plan": recovery_tasks,
                    "current_step": 0,
                    "artifacts": artifacts,
                    "approval_needed": False,
                    "replan_count": replan_count + 1,
                })
            return {
                **state,
                "plan": ordered,
                "current_step": idx,
                "artifacts": artifacts,
                "approval_needed": False,
                "status": "failed",
                "error": res,
            }

        artifacts[task["id"]] = res

    return {
        **state,
        "plan": ordered,
        "current_step": len(ordered),
        "artifacts": artifacts,
        "approval_needed": False,
        "status": "completed",
    }

class _AuraGraphRunner:
    async def ainvoke(self, initial_state: AuraState) -> AuraState:
        return await execute_node(initial_state)

aura_graph = _AuraGraphRunner()
