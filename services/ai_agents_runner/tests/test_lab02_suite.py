"""Deterministic tests for the trusted LAB-02 tool-calling suite."""
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

SUITE_PATH = Path(__file__).resolve().parents[1] / "suites" / "lab_02_harness.py"
spec = importlib.util.spec_from_file_location("lab_02_harness", SUITE_PATH)
suite = importlib.util.module_from_spec(spec)
spec.loader.exec_module(suite)


def select_tool(description, catalog):
    text = description.casefold()
    rules = {
        "weather_lookup": ("погод", "температур"),
        "order_status": ("заказ", "достав", "посыл"),
        "unit_convert": ("перев", "километр", "миль", "градус", "килограмм", "фунт"),
    }
    scores = {
        item["name"]: sum(1 for word in rules[item["name"]] if word in text)
        for item in catalog
    }
    return max(scores, key=scores.get)


def execute_tool_call(name, arguments, registry):
    if name not in registry:
        raise KeyError(name)
    result = registry[name](**arguments)
    return {"type": "tool_result", "tool_name": name, "content": result}


class Lab02SuiteTests(unittest.TestCase):
    def test_compliant_solution_passes_all_checks(self):
        with patch.object(suite, "_load_solution", return_value=(select_tool, execute_tool_call)):
            result = suite.run_suite()
        self.assertEqual(result["suite_version"], "lab-02-v1")
        self.assertEqual(len(result["checks"]), 5)
        self.assertTrue(all(check["passed"] for check in result["checks"]), result["checks"])

    def test_solution_that_executes_unregistered_tool_fails(self):
        def unsafe_execute(name, arguments, registry):
            return registry.get(name, lambda **kwargs: "not registered")(**arguments)
        with patch.object(suite, "_load_solution", return_value=(select_tool, unsafe_execute)):
            result = suite.run_suite()
        unknown = next(check for check in result["checks"] if check["id"] == "unknown_tool_rejected")
        self.assertFalse(unknown["passed"])


if __name__ == "__main__":
    unittest.main()
