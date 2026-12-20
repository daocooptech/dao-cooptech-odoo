#!/usr/bin/env python3
"""Small, fail-closed HTTP front end for an isolated Python execution container.

This service must run on a dedicated runner VM. It requires Docker's runsc
(gVisor) runtime and refuses to execute code if that runtime is unavailable.
Callers can submit source code and select only a fixed server-side allowlisted
lab/suite identifier; they cannot supply tests, images, commands, mounts, or
environment variables.
"""
import hmac
import json
import os
import selectors
import subprocess
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

TOKEN = os.environ.get("RUNNER_TOKEN", "")
IMAGE = os.environ.get("RUNNER_IMAGE", "coop-python-runner:3.12")
HOST = os.environ.get("RUNNER_HOST", "127.0.0.1")
PORT = int(os.environ.get("RUNNER_PORT", "8088"))
MAX_CODE_BYTES = 100_000
MAX_OUTPUT_BYTES = 32_000
DEFAULT_TIMEOUT = 5
MAX_TIMEOUT = 15
MAX_MEMORY_MB = 128
DOCKER = os.environ.get("DOCKER_BIN", "docker")
EXECUTION_SLOTS = threading.BoundedSemaphore(2)


class RequestError(Exception):
    def __init__(self, status, message):
        self.status = status
        self.message = message


def docker_runtime_available():
    try:
        result = subprocess.run(
            [DOCKER, "info", "--format", "{{json .Runtimes}}"],
            check=True, capture_output=True, text=True, timeout=3,
        )
        runtimes = json.loads(result.stdout or "{}")
        return "runsc" in runtimes
    except (OSError, subprocess.SubprocessError, ValueError):
        return False


def _read_limited(process, timeout_seconds):
    selector = selectors.DefaultSelector()
    streams = {"stdout": process.stdout, "stderr": process.stderr}
    buffers = {"stdout": bytearray(), "stderr": bytearray()}
    for name, stream in streams.items():
        os.set_blocking(stream.fileno(), False)
        selector.register(stream, selectors.EVENT_READ, name)
    deadline = time.monotonic() + timeout_seconds
    overflow = False
    while selector.get_map():
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            process.kill()
            raise RequestError(408, "Превышено время выполнения.")
        events = selector.select(min(remaining, 0.1))
        for key, _ in events:
            chunk = os.read(key.fileobj.fileno(), 4096)
            if not chunk:
                selector.unregister(key.fileobj)
                continue
            target = buffers[key.data]
            room = MAX_OUTPUT_BYTES - len(target)
            if room > 0:
                target.extend(chunk[:room])
            if len(chunk) > room:
                overflow = True
                process.kill()
    process.wait(timeout=2)
    if overflow:
        raise RequestError(413, "Превышен лимит объёма вывода.")
    return (
        buffers["stdout"].decode("utf-8", "replace"),
        buffers["stderr"].decode("utf-8", "replace"),
    )


def _terminate_container(process, cidfile):
    """Best-effort cleanup for the Docker CLI and the actual sandbox container."""
    try:
        container_id = Path(cidfile).read_text(encoding="ascii").strip()
        if container_id:
            subprocess.run(
                [DOCKER, "kill", container_id],
                capture_output=True,
                timeout=3,
                check=False,
            )
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        if process.poll() is None:
            process.kill()
        process.wait(timeout=2)
    except (OSError, subprocess.SubprocessError):
        pass


def execute_python(source, timeout_seconds=DEFAULT_TIMEOUT, memory_mb=MAX_MEMORY_MB,
                   lab_code=None, suite_version=None):
    if not docker_runtime_available():
        raise RequestError(503, "Изолированный runtime runsc недоступен; запуск запрещён.")
    with tempfile.TemporaryDirectory(prefix="coop-lab-") as workdir:
        os.chmod(workdir, 0o755)
        code_path = Path(workdir) / ("solution.py" if lab_code else "main.py")
        code_path.write_text(source, encoding="utf-8")
        code_path.chmod(0o444)
        entrypoint = code_path.name
        if lab_code:
            suite_files = {
                ("LAB-01", "lab-01-v1"): "lab_01_harness.py",
                ("LAB-02", "lab-02-v1"): "lab_02_harness.py",
                ("LAB-03", "lab-03-v1"): "lab_03_harness.py",
                ("LAB-04", "lab-04-v1"): "lab_04_harness.py",
                ("LAB-05", "lab-05-v1"): "lab_05_harness.py",
                ("LAB-06", "lab-06-v1"): "lab_06_harness.py",
                ("LAB-07", "lab-07-v1"): "lab_07_harness.py",
                ("LAB-08", "lab-08-v1"): "lab_08_harness.py",
                ("LAB-09", "lab-09-v1"): "lab_09_harness.py",
                ("LAB-10", "lab-10-v1"): "lab_10_harness.py",
                ("LAB-11", "lab-11-v1"): "lab_11_harness.py",
                ("LAB-12", "lab-12-v1"): "lab_12_harness.py",
                ("LAB-13", "lab-13-v1"): "lab_13_harness.py",
                ("LAB-14", "lab-14-v1"): "lab_14_harness.py",
                ("LAB-15", "lab-15-v1"): "lab_15_harness.py",
                ("LAB-16", "lab-16-v1"): "lab_16_harness.py",
                ("LAB-17", "lab-17-v1"): "lab_17_harness.py",
                ("LAB-18", "lab-18-v1"): "lab_18_harness.py",
                ("LAB-19", "lab-19-v1"): "lab_19_harness.py",
                ("LAB-20", "lab-20-v1"): "lab_20_harness.py",
            }
            harness_name = suite_files.get((lab_code, suite_version))
            if not harness_name:
                raise RequestError(400, "Неизвестный набор приёмочных тестов.")
            harness_source = Path(__file__).parent / "suites" / harness_name
            harness_path = Path(workdir) / "harness.py"
            harness_path.write_text(harness_source.read_text(encoding="utf-8"), encoding="utf-8")
            harness_path.chmod(0o444)
            entrypoint = "harness.py"
        cidfile = str(Path(workdir) / "container.cid")
        command = [
            DOCKER, "run", "--rm", "--cidfile", cidfile, "--runtime=runsc",
            "--network=none", "--read-only", "--shm-size=8m",
            "--ulimit=nofile=64:64", "--pids-limit=64", f"--memory={memory_mb}m",
            "--memory-swap", f"{memory_mb}m", "--cpus=0.5",
            "--security-opt=no-new-privileges", "--cap-drop=ALL",
            "--user=65534:65534",
            "--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=16m",
            "--mount", f"type=bind,src={workdir},dst=/workspace,readonly",
            "--workdir=/workspace",
            "--env=PYTHONDONTWRITEBYTECODE=1",
            "--env=PYTHONUNBUFFERED=1",
            IMAGE, "python", "-I", "-B", "/workspace/" + entrypoint,
        ]
        started = time.monotonic()
        process = subprocess.Popen(
            command, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            close_fds=True,
        )
        try:
            stdout, stderr = _read_limited(process, timeout_seconds + 3)
        except Exception:
            # Also clean up on unexpected selector/read/wait errors, not only
            # explicit timeout/output-limit RequestErrors.
            _terminate_container(process, cidfile)
            raise
        execution = {
            "status": "completed" if process.returncode == 0 else "failed",
            "exit_code": process.returncode,
            "stdout": stdout,
            "stderr": stderr,
            "execution_time_ms": int((time.monotonic() - started) * 1000),
        }
        if lab_code and process.returncode == 0:
            try:
                harness_result = json.loads(stdout.splitlines()[-1])
                evaluation = {
                    "suite_version": harness_result["suite_version"],
                    "checks": harness_result["checks"],
                }
                execution["stdout"] = harness_result.get("stdout", "")
                execution["stderr"] = harness_result.get("stderr", "")
                execution["evaluation"] = evaluation
            except (IndexError, KeyError, TypeError, ValueError):
                raise RequestError(500, "Не удалось получить результат доверенных тестов.")
        return execution


class Handler(BaseHTTPRequestHandler):
    server_version = "CoopLabRunner/1.0"

    def _json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path != "/health":
            return self._json(404, {"error": "not_found"})
        healthy = bool(TOKEN) and docker_runtime_available()
        return self._json(200 if healthy else 503, {
            "status": "ok" if healthy else "not_ready",
            "sandbox": "runsc" if healthy else "unavailable",
        })

    def do_POST(self):
        if self.path != "/v1/execute":
            return self._json(404, {"error": "not_found"})
        supplied = self.headers.get("Authorization", "")
        expected = "Bearer " + TOKEN
        if not TOKEN or not hmac.compare_digest(supplied, expected):
            return self._json(401, {"error": "unauthorized"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self._json(400, {"error": "invalid_content_length"})
        if length < 2 or length > MAX_CODE_BYTES + 1024:
            return self._json(413, {"error": "request_too_large"})
        try:
            self.connection.settimeout(5)
            raw_body = self.rfile.read(length)
            if len(raw_body) != length:
                raise RequestError(400, "Неполное тело запроса.")
            payload = json.loads(raw_body)
            allowed = {"source_code", "time_limit_seconds", "memory_limit_mb",
                       "lab_code", "suite_version"}
            if not isinstance(payload, dict) or set(payload) - allowed:
                raise RequestError(400, "Недопустимые поля запроса.")
            lab_code = payload.get("lab_code")
            suite_version = payload.get("suite_version")
            if (lab_code is None) != (suite_version is None):
                raise RequestError(400, "Код лабораторной и версия набора должны передаваться вместе.")
            if lab_code is not None and (lab_code, suite_version) not in {
                ("LAB-01", "lab-01-v1"), ("LAB-02", "lab-02-v1"),
                ("LAB-03", "lab-03-v1"), ("LAB-04", "lab-04-v1"),
                ("LAB-05", "lab-05-v1"), ("LAB-06", "lab-06-v1"),
                ("LAB-07", "lab-07-v1"), ("LAB-08", "lab-08-v1"),
                ("LAB-09", "lab-09-v1"), ("LAB-10", "lab-10-v1"), ("LAB-11", "lab-11-v1"),
                ("LAB-12", "lab-12-v1"), ("LAB-13", "lab-13-v1"), ("LAB-14", "lab-14-v1"),
                ("LAB-15", "lab-15-v1"), ("LAB-16", "lab-16-v1"), ("LAB-17", "lab-17-v1"),
                ("LAB-18", "lab-18-v1"), ("LAB-19", "lab-19-v1"), ("LAB-20", "lab-20-v1")
            }:
                raise RequestError(400, "Неизвестный набор приёмочных тестов.")
            source = payload.get("source_code")
            if not isinstance(source, str) or not source.strip():
                raise RequestError(400, "Поле source_code обязательно.")
            if len(source.encode("utf-8")) > MAX_CODE_BYTES:
                raise RequestError(413, "Исходный код слишком большой.")
            timeout = payload.get("time_limit_seconds", DEFAULT_TIMEOUT)
            memory = payload.get("memory_limit_mb", MAX_MEMORY_MB)
            if (
                type(timeout) is not int or type(memory) is not int
                or not 1 <= timeout <= MAX_TIMEOUT
                or not 32 <= memory <= MAX_MEMORY_MB
            ):
                raise RequestError(400, "Лимиты выполнения должны быть целыми числами в разрешённом диапазоне.")
            if not EXECUTION_SLOTS.acquire(blocking=False):
                return self._json(429, {"error": "runner_busy"})
            try:
                result = execute_python(source, timeout, memory, lab_code, suite_version)
                return self._json(200, result)
            finally:
                EXECUTION_SLOTS.release()
        except RequestError as error:
            return self._json(error.status, {"error": error.message})
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
            return self._json(400, {"error": "invalid_json"})
        except Exception:
            # Do not expose host paths, Docker diagnostics, or environment data.
            return self._json(500, {"error": "runner_internal_error"})

    def log_message(self, fmt, *args):
        # Do not log request bodies, tokens, or student source code.
        print("runner", self.client_address[0], fmt % args, flush=True)


if __name__ == "__main__":
    if not TOKEN:
        raise SystemExit("RUNNER_TOKEN is required")
    if not docker_runtime_available():
        raise SystemExit("Docker runsc runtime is required; refusing unsafe startup")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
