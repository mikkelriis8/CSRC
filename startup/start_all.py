from __future__ import annotations

import argparse
import logging
import shutil
import subprocess
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REQUIRED_SERVICES = {
    "mqtt",
    "logic-controller",
    "sensor-simulator",
    "dashboard",
    "lab-controller",
    "notification-service",
    "mailpit",
}

CLOUD_SERVICES = {"cloud-mqtt-consumer", "cloud-retry-scheduler"}
COMPOSE_OPTIONS: tuple[str, ...] = ()

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s",)
LOGGER = logging.getLogger("CSRC.Startup")


def _run_docker(*args: str, capture: bool = False,) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["docker", "compose", *COMPOSE_OPTIONS, *args[1:]] if args and args[0] == "compose" else ["docker", *args],
        cwd=PROJECT_ROOT,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
        text=True,
        shell=False,
        check=False,
    )


def _validate_environment() -> None:
    if shutil.which("docker") is None:
        raise RuntimeError(
            "Docker was not found. Install Docker Desktop once, then run "
            "'python -m startup.start_all' again."
        )

    compose_check = _run_docker("compose", "version", capture=True)
    if compose_check.returncode != 0:
        raise RuntimeError(
            "Docker is installed, but Docker Compose is unavailable. "
            "A current Docker Desktop installation includes Compose."
        )

    engine_check = _run_docker("info", capture=True)
    if engine_check.returncode != 0:
        raise RuntimeError(
            "Docker is installed, but its engine is not running. "
            "Start Docker Desktop and run CSRC again."
        )


def _start_stack() -> None:
    LOGGER.info("Building and starting CSRC containers...")

    result = _run_docker(
        "compose",
        "up",
        "--build",
        "--detach",
        "--remove-orphans",
    )

    if result.returncode != 0:
        raise RuntimeError("Docker Compose could not start the CSRC stack.")


def _running_services() -> set[str]:
    result = _run_docker(
        "compose",
        "ps",
        "--services",
        "--status",
        "running",
        capture=True,
    )

    if result.returncode != 0:
        return set()

    return {
        line.strip()
        for line in (result.stdout or "").splitlines()
        if line.strip()
    }


def _verify_services(timeout: float = 8.0, *, cloud: bool = False) -> None:
    required = REQUIRED_SERVICES | CLOUD_SERVICES if cloud else REQUIRED_SERVICES
    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:
        running = _running_services()

        if required.issubset(running):
            time.sleep(1.0)
            running = _running_services()
            if required.issubset(running):
                return

        time.sleep(0.5)

    running = _running_services()
    missing = required - running

    LOGGER.error("CSRC service startup failed. Not running: %s", ", ".join(sorted(missing)) or "unknown",)

    LOGGER.error("Recent container logs:")
    _run_docker(
        "compose",
        "logs",
        "--tail",
        "100",
        *sorted(missing or required),
    )

    raise RuntimeError("One or more CSRC services exited during startup.")


def _show_status() -> None:
    LOGGER.info("CSRC containers are running:")
    _run_docker("compose", "ps")


def _follow_logs(*, cloud: bool = False) -> subprocess.Popen[str]:
    LOGGER.info("Following CSRC service logs. Press Ctrl+C to stop CSRC.")

    return subprocess.Popen(
        [
            "docker",
            "compose",
            *COMPOSE_OPTIONS,
            "logs",
            "--follow",
            "--tail",
            "100",
            "logic-controller",
            "sensor-simulator",
            "dashboard",
            "lab-controller",
            "notification-service",
            *(sorted(CLOUD_SERVICES) if cloud else []),
        ],
        cwd=PROJECT_ROOT,
        shell=False,
        text=True,
    )


def _stop_stack() -> None:
    LOGGER.info("Stopping CSRC containers...")
    _run_docker("compose", "down", "--remove-orphans")


def main() -> int:
    global COMPOSE_OPTIONS
    parser = argparse.ArgumentParser(description="Start CSRC")
    parser.add_argument("--cloud", action="store_true", help="Enable the optional Azure uploader")
    args = parser.parse_args()
    COMPOSE_OPTIONS = ("--env-file", ".env.cloud", "--profile", "cloud") if args.cloud else ()
    logs_process: subprocess.Popen[str] | None = None
    stack_started = False

    try:
        LOGGER.info("Starting Campus Smart Room Control...")
        if args.cloud and not (PROJECT_ROOT / ".env.cloud").is_file():
            raise RuntimeError("Copy .env.cloud.example to .env.cloud and set Azure credentials first.")
        _validate_environment()

        _start_stack()
        stack_started = True

        _verify_services(cloud=args.cloud)
        _show_status()

        LOGGER.info("MQTT broker: localhost:1883")
        LOGGER.info("Dashboard: http://localhost:8080")
        LOGGER.info("Mailpit inbox: http://localhost:8025")

        logs_process = _follow_logs(cloud=args.cloud)
        return_code = logs_process.wait()

        return 0 if return_code in (0, 130) else return_code

    except KeyboardInterrupt:
        LOGGER.info("Shutdown requested.")
        return 0
    except RuntimeError as exc:
        LOGGER.error("%s", exc)
        return 1
    finally:
        if logs_process is not None and logs_process.poll() is None:
            logs_process.terminate()
            try:
                logs_process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                logs_process.kill()

        if stack_started:
            _stop_stack()

        LOGGER.info("CSRC stopped.")


if __name__ == "__main__":
    sys.exit(main())
