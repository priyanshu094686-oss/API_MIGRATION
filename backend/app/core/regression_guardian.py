"""Regression Guardian: compares baseline and migrated test results."""

from typing import Any, Dict, List


def evaluate_regression(
    baseline_tests: Dict[str, Any],
    final_tests: Dict[str, Any],
    syntax_errors: List[Dict[str, Any]] | None = None,
) -> Dict[str, Any]:
    """
    Compare baseline vs migrated test outcomes.
    Statuses:
    - SAFE: Tests ran, passed, and no newly detected failures.
    - WARNING: Tests skipped, missing, or verification incomplete.
    - FAILED: New test failures or syntax errors detected.
    """
    syntax_errors = syntax_errors or []
    issues: List[str] = []

    if syntax_errors:
        issues.append(f"{len(syntax_errors)} Python syntax error(s) detected.")
        return {
            "status": "FAILED",
            "new_failures": len(syntax_errors),
            "issues": issues,
            "note": "Syntax errors prevent safe verification.",
        }

    if not final_tests.get("tests_found"):
        issues.append("No existing pytest suite was found; behavioural verification is incomplete.")
        return {
            "status": "WARNING",
            "new_failures": 0,
            "issues": issues,
            "note": "Syntax checks alone do not prove behavioural equivalence.",
        }

    baseline_failed = baseline_tests.get("failed", 0) + baseline_tests.get("errors", 0)
    final_failed = final_tests.get("failed", 0) + final_tests.get("errors", 0)
    final_skipped = final_tests.get("skipped", 0)
    new_failures = max(0, final_failed - baseline_failed)

    if final_failed > 0:
        issues.append(
            f"{final_failed} test failure(s)/error(s) present after migration ({new_failures} newly introduced)."
        )
        return {
            "status": "FAILED",
            "new_failures": new_failures,
            "baseline_passed": baseline_tests.get("passed", 0),
            "final_passed": final_tests.get("passed", 0),
            "issues": issues,
            "note": "Regression detected in automated test suite.",
        }

    if final_skipped > 0:
        issues.append(f"{final_skipped} test(s) were skipped.")
        return {
            "status": "WARNING",
            "new_failures": 0,
            "baseline_passed": baseline_tests.get("passed", 0),
            "final_passed": final_tests.get("passed", 0),
            "issues": issues,
            "note": "All executed tests passed, though skipped tests leave partial coverage.",
        }

    return {
        "status": "SAFE",
        "new_failures": 0,
        "baseline_passed": baseline_tests.get("passed", 0),
        "final_passed": final_tests.get("passed", 0),
        "issues": [],
        "note": "All executed tests passed with no newly detected failures. Passing tests are evidence, not proof of complete behavioural equivalence.",
    }
