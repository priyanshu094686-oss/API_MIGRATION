"""Transparent 0-100 engineering confidence score calculator."""

from typing import Any, Dict, List


def calculate_confidence_score(
    changes: List[Dict[str, Any]],
    detected_calls: List[Dict[str, Any]],
    patches: List[Dict[str, Any]],
    final_tests: Dict[str, Any],
    regression_report: Dict[str, Any],
    syntax_errors: List[Dict[str, Any]] | None = None,
) -> Dict[str, Any]:
    """
    Calculate a transparent 0-100 engineering confidence score:
    - Changelog evidence quality (0-20)
    - AST detection & pattern support (0-20)
    - Patch AST validation (0-20)
    - Test execution & pass rate (0-25)
    - Regression Guardian status (0-15)
    """
    syntax_errors = syntax_errors or []
    factors: Dict[str, Any] = {}

    # 1. Changelog evidence (20)
    if not changes:
        ev_score = 5.0
    else:
        verified_ratio = sum(1 for c in changes if c.get("verified", True)) / len(changes)
        ev_score = round(20.0 * verified_ratio, 1)
    factors["changelog_evidence"] = {"score": ev_score, "max": 20}

    # 2. AST detection certainty (20)
    if not detected_calls:
        ast_score = 15.0 if not syntax_errors else 5.0
    else:
        safe_ratio = sum(1 for d in detected_calls if d.get("safe_to_transform", True)) / len(detected_calls)
        ast_score = round(20.0 * safe_ratio, 1)
    factors["ast_detection"] = {"score": ast_score, "max": 20}

    # 3. Patch validation (20)
    if syntax_errors:
        val_score = 0.0
    elif not patches:
        val_score = 15.0 if not detected_calls else 5.0
    else:
        valid_ratio = sum(1 for p in patches if p.get("validated", True)) / len(patches)
        val_score = round(20.0 * valid_ratio, 1)
    factors["patch_validation"] = {"score": val_score, "max": 20}

    # 4. Test execution (25)
    if not final_tests.get("tests_found"):
        test_score = 5.0  # Missing tests must reduce confidence
    else:
        total = max(1, final_tests.get("total", 1))
        passed = final_tests.get("passed", 0)
        test_score = round(25.0 * (passed / total), 1)
    factors["test_execution"] = {"score": test_score, "max": 25}

    # 5. Regression Guardian (15)
    reg_status = regression_report.get("status", "WARNING")
    if reg_status == "SAFE":
        reg_score = 15.0
    elif reg_status == "WARNING":
        reg_score = 8.0
    else:
        reg_score = 0.0
    factors["regression_guardian"] = {"score": reg_score, "max": 15}

    total_score = round(min(100.0, ev_score + ast_score + val_score + test_score + reg_score), 1)

    if total_score >= 85:
        label = "HIGH CONFIDENCE"
    elif total_score >= 65:
        label = "NEEDS REVIEW"
    else:
        label = "LOW CONFIDENCE"

    return {
        "score": total_score,
        "label": label,
        "factors": factors,
    }
