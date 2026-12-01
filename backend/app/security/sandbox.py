"""Isolated Docker execution sandbox for running Pytest on untrusted repositories."""

import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from app.config import get_settings


@dataclass
class SandboxResult:
    returncode: int
    stdout: str
    stderr: str
    duration_seconds: float
    execution_mode: str  # docker | blocked_no_docker
    timed_out: bool = False


def is_docker_available() -> bool:
    """Check if Docker daemon is reachable."""
    try:
        proc = subprocess.run(
            ["docker", "info"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        return proc.returncode == 0
    except Exception:
        return False


def build_docker_pytest_command(workspace_dir: Path, image: str) -> list[str]:
    """Build hardened Docker run command with network disabled and resource limits."""
    return [
        "docker",
        "run",
        "--rm",
        "--network", "none",
        "--memory", "512m",
        "--cpus", "1.0",
        "--pids-limit", "64",
        "--read-only",
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=64m",
        "-v", f"{workspace_dir.resolve()}:/workspace:ro",
        "-w", "/workspace",
        image,
        "python", "-m", "pytest", "-v", "--tb=short", "-o", "cache_dir=/tmp/.pytest_cache",
    ]


def run_pytest_sandboxed(
    workspace_dir: Path,
    timeout_seconds: Optional[int] = None,
) -> SandboxResult:
    """
    Execute pytest inside an isolated Docker sandbox (--network none, memory/CPU/PID limits,
    read-only rootfs, and strict timeout). Never silently falls back to host execution.
    """
    settings = get_settings()
    timeout = timeout_seconds or settings.TEST_TIMEOUT_SECONDS
    start = time.perf_counter()

    if not settings.DOCKER_SANDBOX_ENABLED:
        return SandboxResult(
            returncode=125,
            stdout="",
            stderr="Docker sandbox is disabled (DOCKER_SANDBOX_ENABLED=false). Refusing to execute untrusted code on the host.",
            duration_seconds=round(time.perf_counter() - start, 3),
            execution_mode="blocked_no_docker",
        )

    if not is_docker_available():
        return SandboxResult(
            returncode=125,
            stdout="",
            stderr="Docker daemon is unavailable. Refusing to execute untrusted repository tests on the host.",
            duration_seconds=round(time.perf_counter() - start, 3),
            execution_mode="blocked_no_docker",
        )

    cmd = build_docker_pytest_command(workspace_dir, settings.DOCKER_SANDBOX_IMAGE)
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return SandboxResult(
            returncode=proc.returncode,
            stdout=proc.stdout,
            stderr=proc.stderr,
            duration_seconds=round(time.perf_counter() - start, 3),
            execution_mode="docker",
        )
    except subprocess.TimeoutExpired as exc:
        return SandboxResult(
            returncode=124,
            stdout=(exc.stdout or "") if isinstance(exc.stdout, str) else "",
            stderr=f"Docker test execution timed out after {timeout}s.",
            duration_seconds=round(time.perf_counter() - start, 3),
            execution_mode="docker",
            timed_out=True,
        )
    except Exception as exc:
        return SandboxResult(
            returncode=125,
            stdout="",
            stderr=f"Docker sandbox execution error: {exc}",
            duration_seconds=round(time.perf_counter() - start, 3),
            execution_mode="blocked_no_docker",
        )
