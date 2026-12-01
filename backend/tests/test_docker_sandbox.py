"""Tests for strict Docker-only sandbox enforcement and container resource limits."""

import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.core.test_runner import run_tests_in_workspace
from app.security.sandbox import build_docker_pytest_command, run_pytest_sandboxed


def test_sandbox_refuses_host_execution_when_docker_disabled(tmp_path: Path):
    (tmp_path / "test_ok.py").write_text("def test_x(): assert True\n", encoding="utf-8")
    fake_settings = SimpleNamespace(
        DOCKER_SANDBOX_ENABLED=False,
        DOCKER_SANDBOX_IMAGE="migrationiq-sandbox:latest",
        TEST_TIMEOUT_SECONDS=10,
    )
    with patch("app.security.sandbox.get_settings", return_value=fake_settings):
        res = run_tests_in_workspace(tmp_path)

    assert res["execution_mode"] == "blocked_no_docker"
    assert res["tests_executed"] is False
    assert res["success"] is False


def test_sandbox_refuses_host_execution_when_docker_unavailable(tmp_path: Path):
    fake_settings = SimpleNamespace(
        DOCKER_SANDBOX_ENABLED=True,
        DOCKER_SANDBOX_IMAGE="migrationiq-sandbox:latest",
        TEST_TIMEOUT_SECONDS=10,
    )
    with patch("app.security.sandbox.get_settings", return_value=fake_settings), patch(
        "app.security.sandbox.is_docker_available", return_value=False
    ):
        res = run_pytest_sandboxed(tmp_path)

    assert res.execution_mode == "blocked_no_docker"
    assert res.returncode == 125
    assert "Refusing to execute" in res.stderr


def test_docker_command_enforces_hardened_limits(tmp_path: Path):
    cmd = build_docker_pytest_command(tmp_path, "migrationiq-sandbox:latest")
    joined = " ".join(cmd)
    assert "--network none" in joined
    assert "--memory 512m" in joined
    assert "--cpus 1.0" in joined
    assert "--pids-limit 64" in joined
    assert "--read-only" in joined
    assert "--tmpfs /tmp:rw,noexec,nosuid,size=64m" in joined
    assert ":/workspace:ro" in joined


def test_docker_sandbox_success_failure_and_timeout(tmp_path: Path):
    fake_settings = SimpleNamespace(
        DOCKER_SANDBOX_ENABLED=True,
        DOCKER_SANDBOX_IMAGE="migrationiq-sandbox:latest",
        TEST_TIMEOUT_SECONDS=5,
    )
    with patch("app.security.sandbox.get_settings", return_value=fake_settings), patch(
        "app.security.sandbox.is_docker_available", return_value=True
    ):
        # Success
        ok_proc = MagicMock(returncode=0, stdout="1 passed in 0.02s\n", stderr="")
        with patch("app.security.sandbox.subprocess.run", return_value=ok_proc):
            ok_res = run_pytest_sandboxed(tmp_path)
        assert ok_res.execution_mode == "docker"
        assert ok_res.returncode == 0

        # Deliberate failure
        fail_proc = MagicMock(returncode=1, stdout="1 failed in 0.03s\n", stderr="")
        with patch("app.security.sandbox.subprocess.run", return_value=fail_proc):
            fail_res = run_pytest_sandboxed(tmp_path)
        assert fail_res.execution_mode == "docker"
        assert fail_res.returncode == 1

        # Timeout
        with patch(
            "app.security.sandbox.subprocess.run",
            side_effect=subprocess.TimeoutExpired(cmd="docker", timeout=5),
        ):
            to_res = run_pytest_sandboxed(tmp_path)
        assert to_res.execution_mode == "docker"
        assert to_res.timed_out is True
        assert to_res.returncode == 124
