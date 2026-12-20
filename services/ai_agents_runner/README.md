# AI Agents Python Runner

A minimal execution service for student Python submissions. It is intentionally
separate from Odoo. It accepts source code only and does not accept caller-
provided commands, images, mounts, environment variables, or test suites.

## Security boundary

**Deploy on a dedicated runner VM, not on the Odoo host.** The API process
controls a Docker daemon and therefore has host-level authority. A stolen
runner token or API vulnerability could compromise that VM. Keep the runner
behind a private network/VPN, firewall its port to the Odoo server only, and
use a long random `RUNNER_TOKEN` stored in a secret manager or root-owned
environment file. Never publish port 8088 to the public Internet.

The service fails closed unless Docker reports the `runsc` runtime (gVisor).
Do not silently remove `--runtime=runsc` or fall back to the default OCI
runtime. Install and maintain Docker and gVisor on the dedicated runner VM.
Use a dedicated non-root service account with access only to that VM's Docker
daemon. Do not mount Odoo data, credentials, SSH keys, or other host paths.

Each submission runs in a fresh container with:
- no network;
- read-only root filesystem and read-only source mount;
- non-root UID, all Linux capabilities dropped, no-new-privileges;
- PID, CPU, memory, wall-clock and output limits;
- small ephemeral `/tmp` tmpfs;
- no host secrets or application data mounted.

This is a baseline, not a substitute for OS patching, monitoring, rate limits,
and periodic isolation testing. A separate VM is a hard deployment requirement.

## Build and run

Build the execution image on the runner VM:

```sh
docker build -t coop-python-runner:3.12 services/ai_agents_runner
```

Install Docker with the gVisor `runsc` runtime configured, then run the API
under a dedicated service manager with:

- `RUNNER_TOKEN`: random secret, at least 32 bytes;
- `RUNNER_HOST`: private interface address (default loopback);
- `RUNNER_PORT`: private port (default 8088);
- `RUNNER_IMAGE`: the image built above.

The API process needs access to the Docker daemon. Do not expose the daemon's
TCP API. Firewall access to the Runner API so only the Odoo host can connect.

Health check: `GET /health`.

Execution: `POST /v1/execute` with `Authorization: Bearer <token>` and JSON:

```json
{
  "source_code": "print(1 + 1)",
  "time_limit_seconds": 5,
  "memory_limit_mb": 128
}
```

For ordinary script requests the service returns stdout, stderr, exit code,
execution time, and completed / failed status. For allowlisted LAB-01 through LAB-20 suites it additionally returns the versioned evaluation checks. Odoo validates the
complete check set and calculates the score itself. Student input never
contains or selects test code.

## Current integration status

This service is not yet connected to Odoo and is not deployed. The API has versioned trusted harnesses for all 20 course labs. Each suite is selected only by the server-side allowlist; students cannot submit test code or choose arbitrary commands. Odoo validates every check ID and calculates partial/full points itself. A successful process exit without a valid trusted evaluation never earns points.

Deployment requires a separate VM with gVisor, private connectivity and secrets stored outside Git. LAB-10, LAB-12 and LAB-14 have contract-level harnesses; their full live integration (MCP client interoperability, real isolation attacks, and OpenTelemetry collector export) remains part of end-to-end QA.
