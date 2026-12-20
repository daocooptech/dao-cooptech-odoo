"""Deterministic tests for the trusted LAB-05 plan harness."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SUITE_PATH = Path(__file__).resolve().parents[1] / "suites" / "lab_05_harness.py"
spec = importlib.util.spec_from_file_location("lab_05_harness", SUITE_PATH)
suite = importlib.util.module_from_spec(spec)
spec.loader.exec_module(suite)


def validate_plan(plan, immutable_goal):
    if not isinstance(plan, dict) or set(plan) != {"goal", "tasks"}:
        raise ValueError("invalid plan shape")
    if plan["goal"] != immutable_goal:
        raise ValueError("goal is immutable")
    tasks = plan["tasks"]
    if not isinstance(tasks, list) or not tasks:
        raise ValueError("tasks must be a non-empty list")
    ids = set()
    in_progress = 0
    for task in tasks:
        if not isinstance(task, dict) or not {"id", "description", "status"} <= set(task):
            raise ValueError("invalid task")
        if task["id"] in ids:
            raise ValueError("duplicate task id")
        ids.add(task["id"])
        if task["status"] not in {"pending", "in_progress", "completed"}:
            raise ValueError("invalid status")
        if task["status"] == "in_progress":
            in_progress += 1
        if task["status"] == "completed" and not task.get("result"):
            raise ValueError("completed task needs result")
    if in_progress > 1:
        raise ValueError("only one task may be in progress")
    return True


def save_plan(plan, path):
    validate_plan(plan, suite.GOAL)
    Path(path).write_text(json.dumps(plan), encoding="utf-8")


def load_plan(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


class Lab05SuiteTests(unittest.TestCase):
    def test_compliant_solution_passes_all_checks(self):
        with patch.object(suite, "_load_solution",
                          return_value=(validate_plan, save_plan, load_plan)):
            result = suite.run_suite()
        self.assertEqual(result["suite_version"], "lab-05-v1")
        self.assertEqual(len(result["checks"]), 6)
        self.assertTrue(all(check["passed"] for check in result["checks"]), result["checks"])

    def test_mutable_goal_is_rejected(self):
        def weak_validate(plan, immutable_goal):
            return isinstance(plan, dict) and isinstance(plan.get("tasks"), list)
        with patch.object(suite, "_load_solution",
                          return_value=(weak_validate, save_plan, load_plan)):
            result = suite.run_suite()
        check = next(item for item in result["checks"] if item["id"] == "immutable_goal")
        self.assertFalse(check["passed"])


if __name__ == "__main__":
    unittest.main()
