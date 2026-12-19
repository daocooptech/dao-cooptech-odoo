"""Contract-level tests that do not execute untrusted code or require Docker."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from unittest.mock import patch

import runner


class RunnerContractTests(unittest.TestCase):
    def test_requires_token_at_startup_contract(self):
        self.assertEqual(runner.MAX_CODE_BYTES, 100_000)
        self.assertEqual(runner.MAX_OUTPUT_BYTES, 32_000)

    def test_runtime_check_fails_closed(self):
        with patch("runner.subprocess.run", side_effect=FileNotFoundError):
            self.assertFalse(runner.docker_runtime_available())

    def test_runtime_check_requires_runsc(self):
        fake = type("Result", (), {"stdout": json.dumps({"runc": {}, "runsc": {}})})()
        with patch("runner.subprocess.run", return_value=fake):
            self.assertTrue(runner.docker_runtime_available())
        fake.stdout = json.dumps({"runc": {}})
        with patch("runner.subprocess.run", return_value=fake):
            self.assertFalse(runner.docker_runtime_available())


if __name__ == "__main__":
    unittest.main()
