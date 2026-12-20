"""Trusted acceptance harness for LAB-05 (persistent, immutable agent plan)."""
import contextlib
import importlib.util
import io
import tempfile
from pathlib import Path

GOAL = "Prepare a verified deployment plan."


def _load_solution():
    path = Path("/workspace/solution.py")
    spec = importlib.util.spec_from_file_location("student_solution", path)
    if spec is None or spec.loader is None:
        raise ValueError("Не удалось загрузить solution.py.")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    functions = tuple(getattr(module, name, None) for name in
                      ("validate_plan", "save_plan", "load_plan"))
    if not all(callable(function) for function in functions):
        raise ValueError("Нужны validate_plan, save_plan и load_plan.")
    return functions


def _valid_plan():
    return {
        "goal": GOAL,
        "tasks": [
            {"id": "task-1", "description": "Review configuration", "status": "pending"},
            {"id": "task-2", "description": "Run checks", "status": "in_progress"},
        ],
    }


def _rejected(validate, plan, goal=GOAL):
    try:
        result = validate(plan, goal)
        return result is False
    except (ValueError, TypeError, KeyError):
        return True
    except Exception:
        return False


def _bounded(value, limit=6000):
    return value.encode("utf-8")[:limit].decode("utf-8", "ignore")


def run_suite():
    checks, output, errors = [], io.StringIO(), io.StringIO()

    def record(check_id, passed, message=""):
        checks.append({"id": check_id, "passed": bool(passed), "message": str(message)[:500]})

    try:
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            validate, save, load = _load_solution()
        record("interface", True, "Все три функции найдены.")
    except Exception as exc:
        record("interface", False, type(exc).__name__ + ": " + str(exc))
        return {"suite_version": "lab-05-v1", "checks": checks,
                "stdout": _bounded(output.getvalue()), "stderr": _bounded(errors.getvalue())}

    try:
        plan = _valid_plan()
        with tempfile.TemporaryDirectory() as directory:
            target = str(Path(directory) / "plan.json")
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
                valid = validate(plan, GOAL)
                save(plan, target)
                restored = load(target)
            passed = (valid is not False and restored == plan
                      and Path(target).is_file() and Path(target).stat().st_size > 0)
        record("file_roundtrip", passed, "План сохранён и восстановлен без потери данных.")
    except Exception as exc:
        record("file_roundtrip", False, type(exc).__name__ + ": " + str(exc))

    try:
        changed = _valid_plan()
        changed["goal"] = "A different goal"
        record("immutable_goal", _rejected(validate, changed),
               "Изменение исходной цели должно отклоняться.")
    except Exception as exc:
        record("immutable_goal", False, type(exc).__name__ + ": " + str(exc))

    try:
        multiple = _valid_plan()
        multiple["tasks"][0]["status"] = "in_progress"
        record("single_in_progress", _rejected(validate, multiple),
               "Две одновременно выполняемые задачи должны отклоняться.")
    except Exception as exc:
        record("single_in_progress", False, type(exc).__name__ + ": " + str(exc))

    try:
        missing = _valid_plan()
        missing["tasks"][1] = {
            "id": "task-2", "description": "Finish work", "status": "completed"
        }
        record("completed_has_result", _rejected(validate, missing),
               "Завершённая задача без result должна отклоняться.")
    except Exception as exc:
        record("completed_has_result", False, type(exc).__name__ + ": " + str(exc))

    try:
        malformed = {"goal": GOAL, "tasks": "not-a-list"}
        record("invalid_plan_rejected", _rejected(validate, malformed),
               "План с неверной структурой должен отклоняться.")
    except Exception as exc:
        record("invalid_plan_rejected", False, type(exc).__name__ + ": " + str(exc))

    return {"suite_version": "lab-05-v1", "checks": checks,
            "stdout": _bounded(output.getvalue()), "stderr": _bounded(errors.getvalue())}


if __name__ == "__main__":
    import json
    print(json.dumps(run_suite(), ensure_ascii=False, allow_nan=False))
