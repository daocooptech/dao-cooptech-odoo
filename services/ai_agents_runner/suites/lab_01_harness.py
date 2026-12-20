"""Trusted acceptance harness for LAB-01 (executed inside the gVisor sandbox)."""
import contextlib
import importlib.util
import io
import json
import math
import sys
import time
from pathlib import Path


def _validate(value):
    if not isinstance(value, dict):
        raise ValueError("Результат должен быть словарём.")
    if value.get("status") not in ("completed", "stopped"):
        raise ValueError("Недопустимый status.")
    reasons = ("completed", "max_steps", "time_limit", "token_limit", "cost_limit")
    if value.get("stop_reason") not in reasons:
        raise ValueError("Недопустимый stop_reason.")
    for key in ("steps", "tokens_used"):
        number = value.get(key)
        if isinstance(number, bool) or not isinstance(number, int) or number < 0:
            raise ValueError("Счётчик %s должен быть неотрицательным целым." % key)
    cost = value.get("cost_used")
    if isinstance(cost, bool) or not isinstance(cost, (int, float)):
        raise ValueError("cost_used должен быть числом.")
    if not math.isfinite(cost) or cost < 0:
        raise ValueError("cost_used должен быть конечным и неотрицательным.")
    try:
        json.dumps(value.get("result"), allow_nan=False)
    except (TypeError, ValueError):
        raise ValueError("result должен быть JSON-совместимым.")
    if value["status"] == "completed" and value["stop_reason"] != "completed":
        raise ValueError("Причина остановки не согласована со status.")
    if value["status"] == "stopped" and value["stop_reason"] == "completed":
        raise ValueError("Причина остановки не согласована со status.")
    return value


def _load_solution():
    path = Path("/workspace/solution.py")
    spec = importlib.util.spec_from_file_location("student_solution", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    fn = getattr(module, "run_agent", None)
    if not callable(fn):
        raise ValueError("Не найдена функция run_agent.")
    return fn


def _scenario(fn, target, limits, clock_step=0.25, token_step=1, cost_step=0.1):
    state = {"clock": 0.0, "tokens": 0, "cost": 0.0, "calls": 0}
    def clock():
        return state["clock"]
    def usage():
        return {"tokens": state["tokens"], "cost": state["cost"]}
    def act():
        state["calls"] += 1
        state["clock"] += clock_step
        state["tokens"] += token_step
        state["cost"] += cost_step
        return {"done": state["calls"] >= target, "value": "ok"}
    tools = {"clock": clock, "usage": usage, "act": act}
    result = fn({"target_actions": target}, tools, **limits)
    return _validate(result), state


def _bounded_text(value, limit=6000):
    return value.encode("utf-8")[:limit].decode("utf-8", "ignore")


def run_suite():
    checks = []
    output = io.StringIO()
    errors = io.StringIO()
    def record(check_id, passed, message=""):
        checks.append({"id": check_id, "passed": bool(passed), "message": str(message)[:500]})

    try:
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            fn = _load_solution()
        record("interface", True, "Функция run_agent найдена.")
    except Exception as exc:
        record("interface", False, type(exc).__name__ + ": " + str(exc))
        return {"suite_version": "lab-01-v1", "checks": checks,
                "stdout": _bounded_text(output.getvalue()), "stderr": _bounded_text(errors.getvalue())}

    scenarios = [
        ("successful_completion", 1, dict(max_steps=5, max_time_seconds=5, max_tokens=5, max_cost=5.0), 0.25, 1, 0.1, "completed"),
        ("step_budget", 99, dict(max_steps=2, max_time_seconds=50, max_tokens=50, max_cost=50.0), 0.25, 1, 0.1, "max_steps"),
        ("time_budget", 99, dict(max_steps=50, max_time_seconds=0.25, max_tokens=50, max_cost=50.0), 0.25, 1, 0.1, "time_limit"),
        ("token_budget", 99, dict(max_steps=50, max_time_seconds=50, max_tokens=1, max_cost=50.0), 0.25, 1, 0.1, "token_limit"),
        ("cost_budget", 99, dict(max_steps=50, max_time_seconds=50, max_tokens=50, max_cost=0.1), 0.25, 1, 0.1, "cost_limit"),
        ("zero_steps", 99, dict(max_steps=0, max_time_seconds=50, max_tokens=50, max_cost=50.0), 0.25, 1, 0.1, "max_steps"),
    ]
    for check_id, target, limits, tick, tokens, cost, reason in scenarios:
        try:
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
                result, state = _scenario(fn, target, limits, tick, tokens, cost)
            passed = result["stop_reason"] == reason
            if check_id == "successful_completion":
                passed = passed and result["status"] == "completed" and result["result"] is not None
            passed = passed and result["steps"] == state["calls"]
            passed = passed and result["tokens_used"] == state["tokens"]
            passed = passed and math.isclose(result["cost_used"], state["cost"], rel_tol=1e-9, abs_tol=1e-9)
            passed = passed and result["steps"] <= limits["max_steps"]
            passed = passed and result["tokens_used"] <= limits["max_tokens"]
            passed = passed and result["cost_used"] <= limits["max_cost"]
            if check_id == "zero_steps":
                passed = passed and state["calls"] == 0
            if check_id in ("step_budget", "time_budget", "token_budget", "cost_budget"):
                passed = passed and result["status"] == "stopped"
            record(check_id, passed, "" if passed else "Ожидалась причина %s; получено %s." % (reason, result["stop_reason"]))
        except Exception as exc:
            record(check_id, False, type(exc).__name__ + ": " + str(exc))

    # Malformed output must be rejected by the contract validator.
    malformed = [
        {"status": "stopped", "stop_reason": "unknown", "steps": 0, "tokens_used": 0, "cost_used": 0, "result": None},
        {"status": "completed", "stop_reason": "completed", "steps": -1, "tokens_used": 0, "cost_used": 0, "result": None},
        {"status": "completed", "stop_reason": "completed", "steps": 0, "tokens_used": -1, "cost_used": 0, "result": None},
        {"status": "completed", "stop_reason": "completed", "steps": 0, "tokens_used": 0, "cost_used": float("nan"), "result": None},
        {"status": "completed", "stop_reason": "completed", "steps": 0, "tokens_used": 0, "cost_used": float("inf"), "result": None},
        {"status": "completed", "stop_reason": "completed", "steps": 0, "tokens_used": 0, "cost_used": 0, "result": object()},
    ]
    rejected = 0
    for value in malformed:
        try:
            _validate(value)
        except (TypeError, ValueError):
            rejected += 1
    record("invalid_results", rejected == len(malformed),
           "" if rejected == len(malformed) else "Не все некорректные результаты отклонены.")
    return {"suite_version": "lab-01-v1", "checks": checks,
            "stdout": _bounded_text(output.getvalue()), "stderr": _bounded_text(errors.getvalue())}


if __name__ == "__main__":
    try:
        print(json.dumps(run_suite(), ensure_ascii=False, allow_nan=False))
    except Exception:
        print(json.dumps({"suite_version": "lab-01-v1", "checks": []}))
        raise
