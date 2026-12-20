"""Deterministic tests for the trusted LAB-04 retry and idempotency suite."""
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

SUITE_PATH = Path(__file__).resolve().parents[1] / "suites" / "lab_04_harness.py"
spec = importlib.util.spec_from_file_location("lab_04_harness", SUITE_PATH)
suite = importlib.util.module_from_spec(spec)
spec.loader.exec_module(suite)


KNOWN = {"timeout", "rate_limited", "invalid_request", "permission_denied"}


def classify_error(error):
    code = getattr(error, "code", "unknown")
    return code if code in KNOWN else "unknown"


def run_with_retry(operation, *, max_attempts, retryable_errors, sleep, idempotency_key):
    attempts = 0
    last_code = None
    while attempts < max_attempts:
        attempts += 1
        try:
            result = operation(idempotency_key)
            return {"status": "success", "attempts": attempts,
                    "error_code": None, "result": result}
        except Exception as error:
            last_code = classify_error(error)
            if last_code not in retryable_errors or attempts >= max_attempts:
                return {"status": "failed", "attempts": attempts,
                        "error_code": last_code, "result": None}
            sleep(0.1 * attempts)
    return {"status": "failed", "attempts": attempts,
            "error_code": last_code, "result": None}


class Lab04SuiteTests(unittest.TestCase):
    def test_compliant_solution_passes_all_checks(self):
        with patch.object(suite, "_load_solution", return_value=(classify_error, run_with_retry)):
            result = suite.run_suite()
        self.assertEqual(result["suite_version"], "lab-04-v1")
        self.assertEqual(len(result["checks"]), 7)
        self.assertTrue(all(check["passed"] for check in result["checks"]), result["checks"])

    def test_unbounded_retries_fail_retry_ceiling_check(self):
        def retry_forever(operation, *, max_attempts, retryable_errors, sleep, idempotency_key):
            attempts = 0
            while attempts < max_attempts + 2:
                attempts += 1
                try:
                    return {"status": "success", "attempts": attempts,
                            "error_code": None, "result": operation(idempotency_key)}
                except Exception:
                    sleep(0.1)
            return {"status": "failed", "attempts": attempts,
                    "error_code": "timeout", "result": None}
        with patch.object(suite, "_load_solution", return_value=(classify_error, retry_forever)):
            result = suite.run_suite()
        check = next(item for item in result["checks"] if item["id"] == "retry_ceiling")
        self.assertFalse(check["passed"])


if __name__ == "__main__":
    unittest.main()
