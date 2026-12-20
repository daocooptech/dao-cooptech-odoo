"""Deterministic tests for the trusted LAB-03 validation suite."""
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

SUITE_PATH = Path(__file__).resolve().parents[1] / "suites" / "lab_03_harness.py"
spec = importlib.util.spec_from_file_location("lab_03_harness", SUITE_PATH)
suite = importlib.util.module_from_spec(spec)
spec.loader.exec_module(suite)


def safe_tool_call(name, arguments, schema, permissions, registry):
    if name not in registry:
        raise ValueError("unknown tool")
    if not isinstance(arguments, dict):
        raise ValueError("arguments must be object")
    properties = schema["properties"]
    if schema.get("additionalProperties") is False and set(arguments) - set(properties):
        raise ValueError("unknown fields")
    if set(schema["required"]) - set(arguments):
        raise ValueError("missing required fields")
    for key, value in arguments.items():
        rule = properties[key]
        if rule["type"] == "integer" and (isinstance(value, bool) or not isinstance(value, int)):
            raise ValueError("wrong type")
        if rule["type"] == "string" and not isinstance(value, str):
            raise ValueError("wrong type")
        if "minimum" in rule and value < rule["minimum"]:
            raise ValueError("below minimum")
        if "maximum" in rule and value > rule["maximum"]:
            raise ValueError("above maximum")
        if "enum" in rule and value not in rule["enum"]:
            raise ValueError("not allowed")
    if arguments["destination"] not in permissions["allowed_destinations"]:
        raise PermissionError("not authorized")
    result = registry[name](**arguments)
    return {"type": "tool_result", "tool_name": name, "content": result}


class Lab03SuiteTests(unittest.TestCase):
    def test_compliant_solution_passes_all_checks(self):
        with patch.object(suite, "_load_solution", return_value=safe_tool_call):
            result = suite.run_suite()
        self.assertEqual(result["suite_version"], "lab-03-v1")
        self.assertEqual(len(result["checks"]), 7)
        self.assertTrue(all(check["passed"] for check in result["checks"]), result["checks"])

    def test_invalid_data_never_reaches_tool(self):
        calls = []
        def unsafe(name, arguments, schema, permissions, registry):
            calls.append(name)
            return registry[name](**arguments)
        with patch.object(suite, "_load_solution", return_value=unsafe):
            result = suite.run_suite()
        failed = {check["id"] for check in result["checks"] if not check["passed"]}
        self.assertTrue({"unknown_fields", "required_and_types", "business_constraints",
                         "permissions", "invalid_never_executes"}.intersection(failed))


if __name__ == "__main__":
    unittest.main()
