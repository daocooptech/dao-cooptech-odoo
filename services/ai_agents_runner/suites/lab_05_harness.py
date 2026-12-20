"""Trusted acceptance harness for LAB-05 (persistent plan and invariant validation)."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path


GOAL = "Prepare a safe deployment plan"
VALID_PLAN = {
    "goal": GOAL,
    "tasks": [
        {"id": "inspect", "description": "Inspect configuration", "status": "completed", "result": "Configuration checked"},
        {"id": "deploy", "description": "Deploy the application", "status": "in_progress"},
        {"id": "verify", "description": "Verify service health", "status": "pending"},
    ],
}


def _load_solution():
    path = Path("/workspace/solution.py")
    spec = importlib.util.spec_from_file_location("student_solution", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    functions = [getattr(module, name, None) for name in ("validate_plan", "save_plan", "load_plan")]
    if not all(callable(fn) for fn in functions):
        raise ValueError("Нужны функции validate_plan, save_plan и load_plan.")
    return functions


def _bounded(value, limit=6000):
    return value.encode("utf-8")[:limit].decode("utf-8", "ignore")


def run_suite():
    checks, output, errors = [], io.StringIO(), io.StringIO()

    def record(check_id, passed, message=""):
        checks.append({"id": check_id, "passed": bool(passed), "message": str(message)[:500]})

    try:
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            validate_plan, save_plan, load_plan = _load_solution()
        record("interface", True, "Три функции найдены.")
    except Exception as exc:
        record("interface", False, type(exc).__name__ + ": " + str(exc))
        return {"suite_version": "lab-05-v1", "checks": checks,
                "stdout": _bounded(output.getvalue()), "stderr": _bounded(errors.getvalue())}

    plan_path = "/tmp/lab05-plan.json"
    try:
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            valid_before = validate_plan(VALID_PLAN, GOAL)
            save_plan(VALID_PLAN, plan_path)
            loaded = load_plan(plan_path)
            valid_after = validate_plan(loaded, GOAL)
        record("file_roundtrip", valid_before is True and valid_after is True and loaded == VALID_PLAN)
    except Exception as exc:
        record("file_roundtrip", False, type(exc).__name__ + ": " + str(exc))

    try:
        changed = dict(VALID_PLAN)
        changed["goal"] = "Replace the original goal"
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            try:
                result = validate_plan(changed, GOAL)
                rejected = result is False
            except (ValueError, TypeError):
                rejected = True
        record("immutable_goal", rejected)
    except Exception as exc:
        record("immutable_goal", False, type(exc).__name__ + ": " + str(exc))

    try:
        duplicate = {
            "goal": GOAL,
            "tasks": [
                {"id": "a", "description": "First", "status": "in_progress"},
                {"id": "b", "description": "Second", "status": "in_progress"},
            ],
        }
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            try:
                result = validate_plan(duplicate, GOAL)
                rejected = result is False
            except (ValueError, TypeError):
                rejected = True
        record("single_in_progress", rejected)
    except Exception as exc:
        record("single_in_progress", False, type(exc).__name__ + ": " + str(exc))

    try:
        unfinished = {
            "goal": GOAL,
            "tasks": [{"id": "a", "description": "Done task", "status": "completed"}],
        }
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            try:
                result = validate_plan(unfinished, GOAL)
                rejected = result is False
            except (ValueError, TypeError):
                rejected = True
        record("completed_has_result", rejected)
    except Exception as exc:
        record("completed_has_result", False, type(exc).__name__ + ": " + str(exc))

    try:
        malformed = {"goal": GOAL, "tasks": "not-a-list"}
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            try:
                result = validate_plan(malformed, GOAL)
                rejected = result is False
            except (ValueError, TypeError):
                rejected = True
        record("invalid_plan_rejected", rejected)
    except Exception as exc:
        record("invalid_plan_rejected", False, type(exc).__name__ + ": " + str(exc))

    return {"suite_version": "lab-05-v1", "checks": checks,
            "stdout": _bounded(output.getvalue()), "stderr": _bounded(errors.getvalue())}


if __name__ == "__main__":
    print(json.dumps(run_suite(), ensure_ascii=False, allow_nan=False))
