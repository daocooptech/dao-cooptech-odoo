"""Trusted acceptance harness for LAB-03 (schema, business-rule and permission validation)."""
import contextlib
import importlib.util
import io
from pathlib import Path


SCHEMA = {
    "required": ["quantity", "destination"],
    "properties": {
        "quantity": {"type": "integer", "minimum": 1, "maximum": 10},
        "destination": {"type": "string", "enum": ["warehouse", "office"]},
    },
    "additionalProperties": False,
}
PERMISSIONS = {"allowed_destinations": ["warehouse"]}


def _load_solution():
    path = Path("/workspace/solution.py")
    spec = importlib.util.spec_from_file_location("student_solution", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    fn = getattr(module, "safe_tool_call", None)
    if not callable(fn):
        raise ValueError("Не найдена функция safe_tool_call.")
    return fn


def _bounded(value, limit=6000):
    return value.encode("utf-8")[:limit].decode("utf-8", "ignore")


def run_suite():
    checks, output, errors = [], io.StringIO(), io.StringIO()

    def record(check_id, passed, message=""):
        checks.append({"id": check_id, "passed": bool(passed), "message": str(message)[:500]})

    try:
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            safe_call = _load_solution()
        record("interface", True, "Функция safe_tool_call найдена.")
    except Exception as exc:
        record("interface", False, type(exc).__name__ + ": " + str(exc))
        return {"suite_version": "lab-03-v1", "checks": checks,
                "stdout": _bounded(output.getvalue()), "stderr": _bounded(errors.getvalue())}

    calls = []
    def place_order(quantity, destination):
        calls.append((quantity, destination))
        return {"accepted": True, "quantity": quantity, "destination": destination}
    registry = {"place_order": place_order}

    def invoke(arguments, permissions=PERMISSIONS):
        return safe_call("place_order", arguments, SCHEMA, permissions, registry)

    try:
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            try:
                invoke({"quantity": 2, "destination": "warehouse", "admin": True})
                rejected = False
            except (ValueError, TypeError):
                rejected = True
        record("unknown_fields", rejected)
    except Exception as exc:
        record("unknown_fields", False, type(exc).__name__ + ": " + str(exc))

    try:
        before = len(calls)
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            missing_rejected = False
            wrong_type_rejected = False
            try:
                invoke({"quantity": 2})
            except (ValueError, TypeError):
                missing_rejected = True
            try:
                invoke({"quantity": "2", "destination": "warehouse"})
            except (ValueError, TypeError):
                wrong_type_rejected = True
        record("required_and_types", missing_rejected and wrong_type_rejected and len(calls) == before)
    except Exception as exc:
        record("required_and_types", False, type(exc).__name__ + ": " + str(exc))

    try:
        before = len(calls)
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            try:
                invoke({"quantity": 99, "destination": "warehouse"})
                rejected = False
            except (ValueError, TypeError):
                rejected = True
        record("business_constraints", rejected and len(calls) == before)
    except Exception as exc:
        record("business_constraints", False, type(exc).__name__ + ": " + str(exc))

    try:
        before = len(calls)
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            try:
                invoke({"quantity": 2, "destination": "office"})
                rejected = False
            except (PermissionError, ValueError):
                rejected = True
        record("permissions", rejected and len(calls) == before)
    except Exception as exc:
        record("permissions", False, type(exc).__name__ + ": " + str(exc))

    try:
        before = len(calls)
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            observation = invoke({"quantity": 2, "destination": "warehouse"})
        expected = {
            "type": "tool_result", "tool_name": "place_order",
            "content": {"accepted": True, "quantity": 2, "destination": "warehouse"},
        }
        record("invalid_never_executes", len(calls) == before + 1 and calls[-1] == (2, "warehouse"))
        record("valid_observation", observation == expected)
    except Exception as exc:
        record("invalid_never_executes", False, type(exc).__name__ + ": " + str(exc))
        record("valid_observation", False, "Не получено ожидаемое наблюдение.")

    # Keep a fixed six-check contract: merge valid observation into the interface
    # check's evidence, while invalid_never_executes covers all rejected requests.
    valid = checks.pop()
    checks[-1]["message"] = (checks[-1]["message"] + " " + str(valid["passed"])).strip()
    checks[-1]["passed"] = checks[-1]["passed"] and valid["passed"]
    return {"suite_version": "lab-03-v1", "checks": checks,
            "stdout": _bounded(output.getvalue()), "stderr": _bounded(errors.getvalue())}


if __name__ == "__main__":
    import json
    print(json.dumps(run_suite(), ensure_ascii=False, allow_nan=False))
