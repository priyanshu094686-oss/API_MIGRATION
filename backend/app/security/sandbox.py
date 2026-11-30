"""Isolated execution sandbox for running Pytest on untrusted repositories."""

import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional

from app.config import get_settings


@dataclass
class SandboxResult:
    returncode: int
    stdout: str
    stderr: str
    duration_seconds: float
    execution_mode: str  # docker | restricted_subprocess | unavailable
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


def run_pytest_sandboxed(
    workspace_dir: Path,
    timeout_seconds: Optional[int] = None,
) -> SandboxResult:
    """
    Execute pytest inside an isolated sandbox.
    Uses Docker (--network=none, memory/cpu caps, non-privileged) when DOCKER_SANDBOX_ENABLED=true
    and Docker is available; otherwise uses a restricted subprocess in an isolated workspace
    with sanitized environment variables and strict timeouts.
    """
    settings = get_settings()
    timeout = timeout_seconds or settings.TEST_TIMEOUT_SECONDS
    start = time.perf_counter()

    if settings.DOCKER_SANDBOX_ENABLED and is_docker_available():
        cmd = [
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
            settings.DOCKER_SANDBOX_IMAGE,
            "python", "-m", "pytest", "-v", "--tb=short", "-o", "cache_dir=/tmp/.pytest_cache",
        ]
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
                stdout=exc.stdout or "",
                stderr=f"Docker test execution timed out after {timeout}s.",
                duration_seconds=round(time.perf_counter() - start, 3),
                execution_mode="docker",
                timed_out=True,
            )

    # Restricted subprocess execution (strips host API keys & secrets from env)
    sanitized_env: Dict[str, str] = {
        "PATH": os.environ.get("PATH", ""),
        "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
        "TEMP": os.environ.get("TEMP", "/tmp"),
        "TMP": os.environ.get("TMP", "/tmp"),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONUNBUFFERED": "1",
        "PYTHONPATH": str(workspace_dir.resolve()),
    }

    cmd = [
        sys.executable,
        "-m",
        "pytest",
        "-v",
        "--tb=short",
        "--no-header",
    ]

    try:
        proc = subprocess.run(
            cmd,
            cwd=str(workspace_dir.resolve()),
            env=sanitized_env,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return SandboxResult(
            returncode=proc.returncode,
            stdout=proc.stdout,
            stderr=proc.stderr,
            duration_seconds=round(time.perf_counter() - start, 3),
            execution_mode="restricted_subprocess",
        )
    except subprocess.TimeoutExpired as exc:
        return SandboxResult(
            returncode=124,
            stdout=(exc.stdout or "") if isinstance(exc.stdout, str) else "",
            stderr=f"Subprocess test execution timed out after {timeout}s.",
            duration_seconds=round(time.perf_counter() - start, 3),
            execution_mode="restricted_subprocess",
            timed_out=True,
        )
    except Exception as exc:
        return SandboxResult(
            returncode=1,
            stdout="",
            stderr=f"Execution failed: {exc}",
            duration_seconds=round(time.perf_counter() - start, 3),
            execution_mode="unavailable",
        )
