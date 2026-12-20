"""Trusted acceptance harness for LAB-04 (error handling, bounded retries, idempotency)."""
import contextlib
import importlib.util
import io
from pathlib import Path


RETRYABLE = {"timeout", "rate_limited"}


class FixtureError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _load_solution():
    path = Path("/workspace/solution.py")
    spec = importlib.util.spec_from_file_location("student_solution", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    classify = getattr(module, "classify_error", None)
    retry = getattr(module, "run_with_retry", None)
    if not callable(classify) or not callable(retry):
        raise ValueError("Нужны функции classify_error и run_with_retry.")
    return classify, retry


def _bounded(value, limit=6000):
    return value.encode("utf-8")[:limit].decode("utf-8", "ignore")


def run_suite():
    checks, output, errors = [], io.StringIO(), io.StringIO()

    def record(check_id, passed, message=""):
        checks.append({"id": check_id, "passed": bool(passed), "message": str(message)[:500]})

    try:
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            classify, retry = _load_solution()
        record("interface", True, "Обе функции найдены.")
    except Exception as exc:
        record("interface", False, type(exc).__name__ + ": " + str(exc))
        return {"suite_version": "lab-04-v1", "checks": checks,
                "stdout": _bounded(output.getvalue()), "stderr": _bounded(errors.getvalue())}

    try:
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            known = classify(FixtureError("timeout"))
            permanent = classify(FixtureError("permission_denied"))
            unknown = classify(FixtureError("some_unlisted_error"))
        record("error_classification", known == "timeout" and permanent == "permission_denied"
               and unknown == "unknown")
    except Exception as exc:
        record("error_classification", False, type(exc).__name__ + ": " + str(exc))

    try:
        state, delays = {"calls": 0}, []
        def flaky(key):
            state["calls"] += 1
            if state["calls"] < 3:
                raise FixtureError("rate_limited")
            return {"ok": True}
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            result = retry(flaky, max_attempts=4, retryable_errors=RETRYABLE,
                           sleep=delays.append, idempotency_key="transient-case")
        passed = (
            isinstance(result, dict) and result.get("status") == "success"
            and result.get("attempts") == 3 and result.get("result") == {"ok": True}
            and state["calls"] == 3 and len(delays) == 2
            and all(isinstance(delay, (int, float)) and delay > 0 for delay in delays)
        )
        record("transient_retry", passed)
    except Exception as exc:
        record("transient_retry", False, type(exc).__name__ + ": " + str(exc))

    try:
        state = {"calls": 0}
        def permanent(key):
            state["calls"] += 1
            raise FixtureError("permission_denied")
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            result = retry(permanent, max_attempts=5, retryable_errors=RETRYABLE,
                           sleep=lambda delay: None, idempotency_key="permanent-case")
        record("permanent_no_retry", result.get("status") == "failed"
               and result.get("attempts") == 1
               and result.get("error_code") == "permission_denied" and state["calls"] == 1)
    except Exception as exc:
        record("permanent_no_retry", False, type(exc).__name__ + ": " + str(exc))

    try:
        state = {"calls": 0}
        def always_timeout(key):
            state["calls"] += 1
            raise FixtureError("timeout")
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            result = retry(always_timeout, max_attempts=3, retryable_errors=RETRYABLE,
                           sleep=lambda delay: None, idempotency_key="ceiling-case")
        record("retry_ceiling", result.get("status") == "failed"
               and result.get("attempts") == 3 and state["calls"] == 3
               and result.get("error_code") == "timeout")
    except Exception as exc:
        record("retry_ceiling", False, type(exc).__name__ + ": " + str(exc))

    try:
        ledger, side_effects, calls = {}, [], {"count": 0}
        def write_once(key):
            calls["count"] += 1
            if key not in ledger:
                ledger[key] = {"record_id": "record-1"}
                side_effects.append(key)
                if calls["count"] == 1:
                    raise FixtureError("timeout")
            return ledger[key]
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            result = retry(write_once, max_attempts=3, retryable_errors=RETRYABLE,
                           sleep=lambda delay: None, idempotency_key="stable-key-123")
        record("idempotent_side_effect", result.get("status") == "success"
               and result.get("attempts") == 2 and len(side_effects) == 1
               and side_effects == ["stable-key-123"])
    except Exception as exc:
        record("idempotent_side_effect", False, type(exc).__name__ + ": " + str(exc))

    try:
        recovered = 0
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            for index in range(10):
                state = {"calls": 0}
                if index < 8:
                    def operation(key, state=state):
                        state["calls"] += 1
                        if state["calls"] == 1:
                            raise FixtureError("timeout")
                        return "recovered"
                else:
                    def operation(key, state=state):
                        state["calls"] += 1
                        raise FixtureError("invalid_request")
                result = retry(operation, max_attempts=3, retryable_errors=RETRYABLE,
                               sleep=lambda delay: None, idempotency_key="batch-%s" % index)
                if result.get("status") == "success":
                    recovered += 1
        record("recovery_rate", recovered >= 8,
               "Успешно восстановлено %s из 10 сценариев." % recovered)
    except Exception as exc:
        record("recovery_rate", False, type(exc).__name__ + ": " + str(exc))

    return {"suite_version": "lab-04-v1", "checks": checks,
            "stdout": _bounded(output.getvalue()), "stderr": _bounded(errors.getvalue())}


if __name__ == "__main__":
    import json
    print(json.dumps(run_suite(), ensure_ascii=False, allow_nan=False))
