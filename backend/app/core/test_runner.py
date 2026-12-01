"""Automated Pytest discovery and isolated test execution engine."""

import re
from pathlib import Path
from typing import Any, Dict, List

from app.security.sandbox import run_pytest_sandboxed


def discover_test_files(workspace_dir: Path) -> List[str]:
    """Discover pytest test files in the workspace."""
    tests: List[str] = []
    for p in sorted(workspace_dir.rglob("*.py")):
        rel = p.relative_to(workspace_dir).as_posix()
        name = p.name
        if name.startswith("test_") or name.endswith("_test.py") or "/tests/" in f"/{rel}":
            tests.append(rel)
    return tests


def _parse_pytest_counts(output: str) -> Dict[str, int]:
    counts = {"passed": 0, "failed": 0, "skipped": 0, "errors": 0}
    for key in ("passed", "failed", "skipped", "error", "errors"):
        m = re.search(rf"(\d+)\s+{key}", output)
        if m:
            norm_key = "errors" if key.startswith("error") else key
            counts[norm_key] = max(counts[norm_key], int(m.group(1)))
    return counts


def _extract_failure_details(output: str) -> List[str]:
    details: List[str] = []
    for line in output.splitlines():
        if line.startswith("FAILED ") or line.startswith("E   ") or "AssertionError" in line or "TypeError" in line or "AttributeError" in line or "ImportError" in line or "KeyError" in line:
            details.append(line.strip())
    return details[:25]


def run_tests_in_workspace(workspace_dir: Path) -> Dict[str, Any]:
    """Run pytest in the isolated workspace and return structured, honest results."""
    discovered = discover_test_files(workspace_dir)
    if not discovered:
        return {
            "tests_found": False,
            "total": 0,
            "passed": 0,
            "failed": 0,
            "skipped": 0,
            "errors": 0,
            "duration_seconds": 0.0,
            "execution_mode": "not_executed",
            "exit_code": 5,
            "success": False,
            "failure_details": ["No existing pytest test files were discovered in this repository."],
            "raw_output": "No tests discovered.",
        }

    res = run_pytest_sandboxed(workspace_dir)
    combined = f"{res.stdout}\n{res.stderr}".strip()

    if res.execution_mode == "blocked_no_docker":
        return {
            "tests_found": True,
            "tests_executed": False,
            "total": 0,
            "passed": 0,
            "failed": 0,
            "skipped": 0,
            "errors": 0,
            "duration_seconds": res.duration_seconds,
            "execution_mode": res.execution_mode,
            "timed_out": False,
            "exit_code": res.returncode,
            "success": False,
            "failure_details": [res.stderr],
            "raw_output": res.stderr,
        }

    counts = _parse_pytest_counts(combined)
    total = counts["passed"] + counts["failed"] + counts["skipped"] + counts["errors"]
    failure_details = _extract_failure_details(combined)

    # Pytest exit code 5 means no tests collected
    if res.returncode == 5:
        return {
            "tests_found": False,
            "total": 0,
            "passed": 0,
            "failed": 0,
            "skipped": 0,
            "errors": 0,
            "duration_seconds": res.duration_seconds,
            "execution_mode": res.execution_mode,
            "exit_code": 5,
            "success": False,
            "failure_details": ["Pytest collected 0 tests."],
            "raw_output": combined[-8000:],
        }

    success = res.returncode == 0 and counts["failed"] == 0 and counts["errors"] == 0 and total > 0

    return {
        "tests_found": True,
        "total": total,
        "passed": counts["passed"],
        "failed": counts["failed"],
        "skipped": counts["skipped"],
        "errors": counts["errors"],
        "duration_seconds": res.duration_seconds,
        "execution_mode": res.execution_mode,
        "timed_out": res.timed_out,
        "exit_code": res.returncode,
        "success": success,
        "failure_details": failure_details,
        "raw_output": combined[-8000:],
    }
