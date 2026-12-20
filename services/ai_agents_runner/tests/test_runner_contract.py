"""Contract-level tests that do not execute untrusted code or require Docker."""
import http.client
import json
import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import runner


class RunnerContractTests(unittest.TestCase):
    def setUp(self):
        runner.TOKEN = "test-token"
        self.server = runner.ThreadingHTTPServer(("127.0.0.1", 0), runner.Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def post(self, payload, token="test-token"):
        body = json.dumps(payload).encode("utf-8")
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port)
        try:
            connection.request(
                "POST", "/v1/execute", body=body,
                headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
            )
            response = connection.getresponse()
            data = json.loads(response.read().decode("utf-8"))
            return response.status, data
        finally:
            connection.close()

    def test_request_limits_are_bounded(self):
        self.assertEqual(runner.MAX_CODE_BYTES, 100_000)
        self.assertEqual(runner.MAX_OUTPUT_BYTES, 32_000)
        self.assertEqual(runner.MAX_TIMEOUT, 15)
        self.assertEqual(runner.MAX_MEMORY_MB, 128)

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

    def test_rejects_missing_or_wrong_token(self):
        status, result = self.post({"source_code": "print(1)"}, token="wrong")
        self.assertEqual(status, 401)
        self.assertEqual(result["error"], "unauthorized")

    def test_rejects_caller_supplied_test_or_command_fields(self):
        status, result = self.post({"source_code": "print(1)", "test_code": "assert True"})
        self.assertEqual(status, 400)
        self.assertIn("error", result)

    def test_rejects_unknown_acceptance_suite(self):
        status, result = self.post({
            "source_code": "print(1)", "lab_code": "LAB-99",
            "suite_version": "unknown",
        })
        self.assertEqual(status, 400)
        self.assertIn("error", result)

    def test_accepts_lab01_suite_and_returns_evaluation(self):
        expected = {
            "status": "completed", "exit_code": 0, "stdout": "",
            "stderr": "", "execution_time_ms": 3,
            "evaluation": {"suite_version": "lab-01-v1", "checks": []},
        }
        with patch("runner.execute_python", return_value=expected) as execute:
            status, result = self.post({
                "source_code": "def run_agent(*args, **kwargs): pass",
                "lab_code": "LAB-01", "suite_version": "lab-01-v1",
            })
        self.assertEqual(status, 200)
        self.assertEqual(result, expected)
        execute.assert_called_once_with(
            "def run_agent(*args, **kwargs): pass",
            runner.DEFAULT_TIMEOUT, runner.MAX_MEMORY_MB, "LAB-01", "lab-01-v1",
        )

    def test_accepts_lab02_suite_and_returns_evaluation(self):
        expected = {
            "status": "completed", "exit_code": 0, "stdout": "",
            "stderr": "", "execution_time_ms": 3,
            "evaluation": {"suite_version": "lab-02-v1", "checks": []},
        }
        source = "def select_tool(*args): pass\\ndef execute_tool_call(*args): pass"
        with patch("runner.execute_python", return_value=expected) as execute:
            status, result = self.post({
                "source_code": source, "lab_code": "LAB-02",
                "suite_version": "lab-02-v1",
            })
        self.assertEqual(status, 200)
        self.assertEqual(result, expected)
        execute.assert_called_once_with(
            source, runner.DEFAULT_TIMEOUT, runner.MAX_MEMORY_MB, "LAB-02", "lab-02-v1",
        )

    def test_accepts_lab03_suite_and_returns_evaluation(self):
        expected = {
            "status": "completed", "exit_code": 0, "stdout": "",
            "stderr": "", "execution_time_ms": 3,
            "evaluation": {"suite_version": "lab-03-v1", "checks": []},
        }
        source = "def safe_tool_call(*args): pass"
        with patch("runner.execute_python", return_value=expected) as execute:
            status, result = self.post({
                "source_code": source, "lab_code": "LAB-03",
                "suite_version": "lab-03-v1",
            })
        self.assertEqual(status, 200)
        self.assertEqual(result, expected)
        execute.assert_called_once_with(
            source, runner.DEFAULT_TIMEOUT, runner.MAX_MEMORY_MB, "LAB-03", "lab-03-v1",
        )

    def test_accepts_lab04_suite_and_returns_evaluation(self):
        expected = {
            "status": "completed", "exit_code": 0, "stdout": "",
            "stderr": "", "execution_time_ms": 3,
            "evaluation": {"suite_version": "lab-04-v1", "checks": []},
        }
        source = "def classify_error(error): pass\\ndef run_with_retry(*args, **kwargs): pass"
        with patch("runner.execute_python", return_value=expected) as execute:
            status, result = self.post({
                "source_code": source, "lab_code": "LAB-04",
                "suite_version": "lab-04-v1",
            })
        self.assertEqual(status, 200)
        self.assertEqual(result, expected)
        execute.assert_called_once_with(
            source, runner.DEFAULT_TIMEOUT, runner.MAX_MEMORY_MB, "LAB-04", "lab-04-v1",
        )

    def test_accepts_lab05_suite_and_returns_evaluation(self):
        expected = {
            "status": "completed", "exit_code": 0, "stdout": "",
            "stderr": "", "execution_time_ms": 3,
            "evaluation": {"suite_version": "lab-05-v1", "checks": []},
        }
        source = "def validate_plan(*args): pass\\ndef save_plan(*args): pass\\ndef load_plan(*args): pass"
        with patch("runner.execute_python", return_value=expected) as execute:
            status, result = self.post({
                "source_code": source, "lab_code": "LAB-05",
                "suite_version": "lab-05-v1",
            })
        self.assertEqual(status, 200)
        self.assertEqual(result, expected)
        execute.assert_called_once_with(
            source, runner.DEFAULT_TIMEOUT, runner.MAX_MEMORY_MB, "LAB-05", "lab-05-v1",
        )

    def test_rejects_boolean_and_fractional_resource_limits(self):
        for field, value in (
            ("time_limit_seconds", True),
            ("time_limit_seconds", 1.5),
            ("memory_limit_mb", False),
            ("memory_limit_mb", 64.5),
        ):
            with self.subTest(field=field, value=value):
                status, result = self.post({"source_code": "print(1)", field: value})
                self.assertEqual(status, 400)
                self.assertIn("error", result)

    def test_accepts_source_only_and_returns_execution_result(self):
        expected = {
            "status": "completed", "exit_code": 0, "stdout": "2\\n",
            "stderr": "", "execution_time_ms": 3,
        }
        with patch("runner.execute_python", return_value=expected) as execute:
            status, result = self.post({"source_code": "print(1 + 1)"})
        self.assertEqual(status, 200)
        self.assertEqual(result, expected)
        execute.assert_called_once_with(
                "print(1 + 1)", runner.DEFAULT_TIMEOUT, runner.MAX_MEMORY_MB, None, None
            )

    def test_accepts_lab07_suite_and_returns_evaluation(self):
        expected = {"status":"completed","exit_code":0,"stdout":"","stderr":"","execution_time_ms":3,"evaluation":{"suite_version":"lab-07-v1","checks":[]}}
        source = "def compact_context(*args, **kwargs): pass"
        with patch("runner.execute_python", return_value=expected) as execute:
            status, result = self.post({"source_code":source,"lab_code":"LAB-07","suite_version":"lab-07-v1"})
        self.assertEqual(status,200); self.assertEqual(result,expected)
        execute.assert_called_once_with(source,runner.DEFAULT_TIMEOUT,runner.MAX_MEMORY_MB,"LAB-07","lab-07-v1")

    def test_accepts_lab09_suite_and_returns_evaluation(self):
        expected = {"status":"completed","exit_code":0,"stdout":"","stderr":"","execution_time_ms":3,"evaluation":{"suite_version":"lab-09-v1","checks":[]}}
        source = "def build_index(*args, **kwargs): pass"
        with patch("runner.execute_python", return_value=expected) as execute:
            status, result = self.post({"source_code":source,"lab_code":"LAB-09","suite_version":"lab-09-v1"})
        self.assertEqual(status,200); self.assertEqual(result,expected)
        execute.assert_called_once_with(source,runner.DEFAULT_TIMEOUT,runner.MAX_MEMORY_MB,"LAB-09","lab-09-v1")

    def test_accepts_lab10_suite_and_returns_evaluation(self):
        expected = {"status":"completed","exit_code":0,"stdout":"","stderr":"","execution_time_ms":3,"evaluation":{"suite_version":"lab-10-v1","checks":[]}}
        source = "def handle_mcp_message(*args, **kwargs): pass"
        with patch("runner.execute_python", return_value=expected) as execute:
            status, result = self.post({"source_code":source,"lab_code":"LAB-10","suite_version":"lab-10-v1"})
        self.assertEqual(status,200); self.assertEqual(result,expected)
        execute.assert_called_once_with(source,runner.DEFAULT_TIMEOUT,runner.MAX_MEMORY_MB,"LAB-10","lab-10-v1")

    def test_accepts_lab12_suite_and_returns_evaluation(self):
        expected = {"status":"completed","exit_code":0,"stdout":"","stderr":"","execution_time_ms":3,"evaluation":{"suite_version":"lab-12-v1","checks":[]}}
        source = "def sandbox_config(): return {}"
        with patch("runner.execute_python", return_value=expected) as execute:
            status, result = self.post({"source_code":source,"lab_code":"LAB-12","suite_version":"lab-12-v1"})
        self.assertEqual(status,200); self.assertEqual(result,expected)
        execute.assert_called_once_with(source,runner.DEFAULT_TIMEOUT,runner.MAX_MEMORY_MB,"LAB-12","lab-12-v1")

    def test_accepts_lab13_suite_and_returns_evaluation(self):
        expected = {"status":"completed","exit_code":0,"stdout":"","stderr":"","execution_time_ms":3,"evaluation":{"suite_version":"lab-13-v1","checks":[]}}
        source = "def evaluate_golden_set(*args, **kwargs): pass"
        with patch("runner.execute_python", return_value=expected) as execute:
            status, result = self.post({"source_code":source,"lab_code":"LAB-13","suite_version":"lab-13-v1"})
        self.assertEqual(status,200); self.assertEqual(result,expected)
        execute.assert_called_once_with(source,runner.DEFAULT_TIMEOUT,runner.MAX_MEMORY_MB,"LAB-13","lab-13-v1")

    def test_accepts_lab15_suite_and_returns_evaluation(self):
        expected = {"status":"completed","exit_code":0,"stdout":"","stderr":"","execution_time_ms":3,"evaluation":{"suite_version":"lab-15-v1","checks":[]}}
        source = "def supervise(*args, **kwargs): pass"
        with patch("runner.execute_python", return_value=expected) as execute:
            status, result = self.post({"source_code":source,"lab_code":"LAB-15","suite_version":"lab-15-v1"})
        self.assertEqual(status,200); self.assertEqual(result,expected)
        execute.assert_called_once_with(source,runner.DEFAULT_TIMEOUT,runner.MAX_MEMORY_MB,"LAB-15","lab-15-v1")

    def test_accepts_lab16_suite_and_returns_evaluation(self):
        expected = {"status":"completed","exit_code":0,"stdout":"","stderr":"","execution_time_ms":3,"evaluation":{"suite_version":"lab-16-v1","checks":[]}}
        source = "def classify_untrusted_content(*args, **kwargs): pass"
        with patch("runner.execute_python", return_value=expected) as execute:
            status, result = self.post({"source_code":source,"lab_code":"LAB-16","suite_version":"lab-16-v1"})
        self.assertEqual(status,200); self.assertEqual(result,expected)
        execute.assert_called_once_with(source,runner.DEFAULT_TIMEOUT,runner.MAX_MEMORY_MB,"LAB-16","lab-16-v1")

    def test_accepts_lab18_suite_and_returns_evaluation(self):
        expected = {"status":"completed","exit_code":0,"stdout":"","stderr":"","execution_time_ms":3,"evaluation":{"suite_version":"lab-18-v1","checks":[]}}
        source = "def load_prompt(*args, **kwargs): pass"
        with patch("runner.execute_python", return_value=expected) as execute:
            status, result = self.post({"source_code":source,"lab_code":"LAB-18","suite_version":"lab-18-v1"})
        self.assertEqual(status,200); self.assertEqual(result,expected)
        execute.assert_called_once_with(source,runner.DEFAULT_TIMEOUT,runner.MAX_MEMORY_MB,"LAB-18","lab-18-v1")

    def test_accepts_lab19_suite_and_returns_evaluation(self):
        expected = {"status":"completed","exit_code":0,"stdout":"","stderr":"","execution_time_ms":3,"evaluation":{"suite_version":"lab-19-v1","checks":[]}}
        source = "def select_variant(*args, **kwargs): pass"
        with patch("runner.execute_python", return_value=expected) as execute:
            status, result = self.post({"source_code":source,"lab_code":"LAB-19","suite_version":"lab-19-v1"})
        self.assertEqual(status,200); self.assertEqual(result,expected)
        execute.assert_called_once_with(source,runner.DEFAULT_TIMEOUT,runner.MAX_MEMORY_MB,"LAB-19","lab-19-v1")

    def test_accepts_lab20_suite_and_returns_evaluation(self):
        expected = {"status":"completed","exit_code":0,"stdout":"","stderr":"","execution_time_ms":3,"evaluation":{"suite_version":"lab-20-v1","checks":[]}}
        source = "def classify_failure(*args, **kwargs): pass"
        with patch("runner.execute_python", return_value=expected) as execute:
            status, result = self.post({"source_code":source,"lab_code":"LAB-20","suite_version":"lab-20-v1"})
        self.assertEqual(status,200); self.assertEqual(result,expected)
        execute.assert_called_once_with(source,runner.DEFAULT_TIMEOUT,runner.MAX_MEMORY_MB,"LAB-20","lab-20-v1")

    def test_accepts_lab17_suite_and_returns_evaluation(self):
        expected = {"status":"completed","exit_code":0,"stdout":"","stderr":"","execution_time_ms":3,"evaluation":{"suite_version":"lab-17-v1","checks":[]}}
        source = "def run_with_budget(*args, **kwargs): pass"
        with patch("runner.execute_python", return_value=expected) as execute:
            status, result = self.post({"source_code":source,"lab_code":"LAB-17","suite_version":"lab-17-v1"})
        self.assertEqual(status,200); self.assertEqual(result,expected)
        execute.assert_called_once_with(source,runner.DEFAULT_TIMEOUT,runner.MAX_MEMORY_MB,"LAB-17","lab-17-v1")

    def test_accepts_lab14_suite_and_returns_evaluation(self):
        expected = {"status":"completed","exit_code":0,"stdout":"","stderr":"","execution_time_ms":3,"evaluation":{"suite_version":"lab-14-v1","checks":[]}}
        source = "def create_span(*args, **kwargs): pass"
        with patch("runner.execute_python", return_value=expected) as execute:
            status, result = self.post({"source_code":source,"lab_code":"LAB-14","suite_version":"lab-14-v1"})
        self.assertEqual(status,200); self.assertEqual(result,expected)
        execute.assert_called_once_with(source,runner.DEFAULT_TIMEOUT,runner.MAX_MEMORY_MB,"LAB-14","lab-14-v1")

    def test_accepts_lab11_suite_and_returns_evaluation(self):
        expected = {"status":"completed","exit_code":0,"stdout":"","stderr":"","execution_time_ms":3,"evaluation":{"suite_version":"lab-11-v1","checks":[]}}
        source = "def rerank_results(*args, **kwargs): pass"
        with patch("runner.execute_python", return_value=expected) as execute:
            status, result = self.post({"source_code":source,"lab_code":"LAB-11","suite_version":"lab-11-v1"})
        self.assertEqual(status,200); self.assertEqual(result,expected)
        execute.assert_called_once_with(source,runner.DEFAULT_TIMEOUT,runner.MAX_MEMORY_MB,"LAB-11","lab-11-v1")

    def test_accepts_lab08_suite_and_returns_evaluation(self):
        expected = {"status":"completed","exit_code":0,"stdout":"","stderr":"","execution_time_ms":3,"evaluation":{"suite_version":"lab-08-v1","checks":[]}}
        source = "def save_episode(*args, **kwargs): pass"
        with patch("runner.execute_python", return_value=expected) as execute:
            status, result = self.post({"source_code":source,"lab_code":"LAB-08","suite_version":"lab-08-v1"})
        self.assertEqual(status,200); self.assertEqual(result,expected)
        execute.assert_called_once_with(source,runner.DEFAULT_TIMEOUT,runner.MAX_MEMORY_MB,"LAB-08","lab-08-v1")

    def test_accepts_lab06_suite_and_returns_evaluation(self):
        expected = {"status":"completed","exit_code":0,"stdout":"","stderr":"",
                    "execution_time_ms":3,"evaluation":{"suite_version":"lab-06-v1","checks":[]}}
        source = "def review_with_reflection(*args, **kwargs): pass"
        with patch("runner.execute_python", return_value=expected) as execute:
            status, result = self.post({"source_code":source,"lab_code":"LAB-06","suite_version":"lab-06-v1"})
        self.assertEqual(status,200)
        self.assertEqual(result,expected)
        execute.assert_called_once_with(source,runner.DEFAULT_TIMEOUT,runner.MAX_MEMORY_MB,"LAB-06","lab-06-v1")


    def test_terminate_container_kills_container_and_process(self):
        process = unittest.mock.Mock()
        process.poll.return_value = None
        with patch("runner.Path.read_text", return_value="container-id"), patch("runner.subprocess.run") as run:
            runner._terminate_container(process, "/tmp/container.cid")
        run.assert_called_once_with(
            [runner.DOCKER, "kill", "container-id"],
            capture_output=True, timeout=3, check=False
        )
        process.kill.assert_called_once_with()
        process.wait.assert_called_once_with(timeout=2)

    def test_terminate_container_handles_missing_cid_file(self):
        process = unittest.mock.Mock()
        process.poll.return_value = None
        with patch("runner.Path.read_text", side_effect=FileNotFoundError), patch("runner.subprocess.run") as run:
            runner._terminate_container(process, "/tmp/missing.cid")
        run.assert_not_called()
        process.kill.assert_called_once_with()
        process.wait.assert_called_once_with(timeout=2)

if __name__ == "__main__":
    unittest.main()
