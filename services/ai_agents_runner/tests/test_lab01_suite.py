"""Deterministic tests for the trusted LAB-01 acceptance suite."""
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

SUITE_PATH = Path(__file__).resolve().parents[1] / "suites" / "lab_01_harness.py"
spec = importlib.util.spec_from_file_location("lab_01_harness", SUITE_PATH)
suite = importlib.util.module_from_spec(spec)
spec.loader.exec_module(suite)


def compliant_agent(task, tools, *, max_steps, max_time_seconds, max_tokens, max_cost):
    start = tools["clock"]()
    steps = 0
    usage = tools["usage"]()
    tokens = usage["tokens"]
    cost = usage["cost"]
    while True:
        if steps >= max_steps:
            reason = "max_steps"
            break
        if tools["clock"]() - start >= max_time_seconds:
            reason = "time_limit"
            break
        usage = tools["usage"]()
        tokens, cost = usage["tokens"], usage["cost"]
        if tokens >= max_tokens:
            reason = "token_limit"
            break
        if cost >= max_cost:
            reason = "cost_limit"
            break
        action_result = tools["act"]()
        steps += 1
        usage = tools["usage"]()
        tokens, cost = usage["tokens"], usage["cost"]
        if action_result["done"]:
            reason = "completed"
            break
    return {
        "status": "completed" if reason == "completed" else "stopped",
        "stop_reason": reason,
        "steps": steps,
        "tokens_used": tokens,
        "cost_used": cost,
        "result": {"steps": steps},
    }


class Lab01SuiteTests(unittest.TestCase):
    def test_compliant_solution_passes_all_eight_checks(self):
        with patch.object(suite, "_load_solution", return_value=compliant_agent):
            result = suite.run_suite()
        self.assertEqual(result["suite_version"], "lab-01-v1")
        self.assertEqual(len(result["checks"]), 8)
        self.assertTrue(all(check["passed"] for check in result["checks"]), result["checks"])

    def test_broken_solution_does_not_pass_all_checks(self):
        def broken(*args, **kwargs):
            return {
                "status": "completed", "stop_reason": "completed",
                "steps": 0, "tokens_used": 0, "cost_used": 0,
                "result": None,
            }
        with patch.object(suite, "_load_solution", return_value=broken):
            result = suite.run_suite()
        self.assertFalse(all(check["passed"] for check in result["checks"]))


if __name__ == "__main__":
    unittest.main()
