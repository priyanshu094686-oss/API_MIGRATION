"""Autonomous self-correction loop for fixing post-migration test failures."""

import ast
import hashlib
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.core.patch_generator import generate_unified_diff
from app.core.patch_validator import validate_patch
from app.core.test_runner import run_tests_in_workspace
from app.llm.base_provider import BaseProvider
from app.models.schemas import PatchItem


def _hash_code(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _extract_failing_file_from_traceback(
    raw_output: str,
    workspace_dir: Path,
    patched_files: List[str],
) -> Optional[str]:
    """Identify the source file referenced in the pytest failure traceback."""
    for match in re.finditer(r"([A-Za-z0-9_\\/.\-]+\.py):(\d+):", raw_output):
        candidate = match.group(1).replace("\\", "/")
        for pf in patched_files:
            if candidate.endswith(pf) or pf.endswith(candidate):
                return pf
    # Fallback: check if any non-test patched file is mentioned
    for pf in patched_files:
        if pf in raw_output:
            return pf
    return patched_files[0] if patched_files else None


def _deterministic_self_fix(
    file_path: str,
    source_code: str,
    test_output: str,
    changelog_text: str,
) -> Optional[Tuple[str, str]]:
    """
    Deterministic failure-driven corrector when no external LLM is configured or LLM fails.
    Inspects actual pytest errors (TypeError, KeyError, AttributeError, AssertionError)
    against changelog context to synthesize a targeted fix.
    """
    lines = source_code.splitlines()

    # Case 1: KeyError (e.g. response dictionary key renamed in v2.0, like 'tx_id' -> 'transaction_id' or 'status_code' -> 'status')
    key_err = re.search(r"KeyError:\s*['\"]([A-Za-z0-9_]+)['\"]", test_output)
    if key_err:
        missing_key = key_err.group(1)
        # Search changelog for replacement key mapping
        m = re.search(
            rf"`?{re.escape(missing_key)}`?\s*(?:->|→|renamed to|replaced by)\s*`?([A-Za-z0-9_]+)`?",
            changelog_text,
            re.IGNORECASE,
        )
        if m:
            new_key = m.group(1)
            updated = source_code.replace(f'["{missing_key}"]', f'["{new_key}"]').replace(
                f"['{missing_key}']", f"['{new_key}']"
            ).replace(f'.get("{missing_key}"', f'.get("{new_key}"').replace(f".get('{missing_key}'", f".get('{new_key}'")
            if updated != source_code:
                return updated, f"Fixed KeyError `{missing_key}` -> `{new_key}` based on pytest traceback and changelog."

    # Case 2: TypeError unexpected keyword argument 'old_kw'
    kw_err = re.search(r"unexpected keyword argument ['\"]([A-Za-z0-9_]+)['\"]", test_output)
    if kw_err:
        bad_kw = kw_err.group(1)
        m = re.search(
            rf"`?{re.escape(bad_kw)}`?\s*(?:->|→|renamed to|changed to)\s*`?([A-Za-z0-9_]+)`?",
            changelog_text,
            re.IGNORECASE,
        )
        if m:
            new_kw = m.group(1)
            updated = re.sub(rf"\b{re.escape(bad_kw)}\s*=", f"{new_kw}=", source_code)
            if updated != source_code:
                return updated, f"Fixed unexpected keyword argument `{bad_kw}` -> `{new_kw}` from pytest TypeError."

    # Case 3: AttributeError: object has no attribute 'old_attr'
    attr_err = re.search(r"has no attribute ['\"]([A-Za-z0-9_]+)['\"]", test_output)
    if attr_err:
        bad_attr = attr_err.group(1)
        m = re.search(
            rf"`?(?:[A-Za-z0-9_]+\.)?{re.escape(bad_attr)}`?\s*(?:->|→|renamed to)\s*`?(?:[A-Za-z0-9_]+\.)?([A-Za-z0-9_]+)`?",
            changelog_text,
            re.IGNORECASE,
        )
        if m:
            new_attr = m.group(1)
            updated = re.sub(rf"\.{re.escape(bad_attr)}\b", f".{new_attr}", source_code)
            if updated != source_code:
                return updated, f"Fixed AttributeError `.{bad_attr}` -> `.{new_attr}` from pytest traceback."

    # Case 4: AssertionError on cents vs dollars / multiplier or status string
    if "AssertionError" in test_output and "cents" in changelog_text.lower():
        # Check if amount_cents=amount was passed instead of amount_cents=int(amount * 100)
        if "amount_cents=amount" in source_code:
            updated = source_code.replace("amount_cents=amount", "amount_cents=int(amount * 100)")
            return updated, "Converted dollar `amount` to integer `amount_cents=int(amount * 100)` per v2.0 breaking currency unit change."

    return None


def run_self_correction_loop(
    workspace_dir: Path,
    patches: List[PatchItem],
    initial_test_result: Dict[str, Any],
    changelog_text: str,
    provider: Optional[BaseProvider] = None,
    max_retries: int = 3,
) -> Dict[str, Any]:
    """
    Autonomous self-correction loop:
    Inspects test failures -> generates corrective patch -> validates AST -> applies -> reruns pytest.
    Prevents infinite loops and never applies identical failed patches.
    """
    attempts: List[Dict[str, Any]] = []
    current_test = initial_test_result
    patched_files = [p.file_path for p in patches]
    seen_hashes = set()

    for p in patches:
        seen_hashes.add((p.file_path, _hash_code(p.modified_code)))

    for attempt_num in range(1, max_retries + 1):
        if current_test.get("success") or not current_test.get("tests_found"):
            break

        raw_output = current_test.get("raw_output", "")
        target_rel = _extract_failing_file_from_traceback(raw_output, workspace_dir, patched_files)
        if not target_rel:
            attempts.append(
                {
                    "attempt": attempt_num,
                    "status": "aborted",
                    "reason": "Could not identify a target source file from test failure.",
                    "test_result": current_test,
                }
            )
            break

        target_path = (workspace_dir / target_rel).resolve()
        current_code = target_path.read_text(encoding="utf-8", errors="replace")

        new_code: Optional[str] = None
        explanation = ""

        # Try AI provider first if available
        if provider is not None:
            try:
                prompt = (
                    f"Pytest failed after migrating `{target_rel}`.\n"
                    f"Attempt: {attempt_num}/{max_retries}\n\n"
                    f"Pytest failure output:\n```\n{raw_output[-4000:]}\n```\n\n"
                    f"Changelog context:\n{changelog_text[:4000]}\n\n"
                    f"Current `{target_rel}`:\n```python\n{current_code}\n```\n\n"
                    f"Previous attempts: {[a.get('explanation') for a in attempts]}\n\n"
                    "Fix the migration bug in this file so tests pass. Return JSON with `modified_code` and `explanation`."
                )
                resp = provider.generate_structured(
                    prompt,
                    schema_hint='{"modified_code": "complete fixed python file", "explanation": "root cause and fix"}',
                )
                candidate = resp.get("modified_code")
                if candidate and candidate != current_code:
                    new_code = candidate
                    explanation = resp.get("explanation", "AI-generated self-correction patch.")
            except Exception:
                new_code = None

        # Fallback or offline deterministic self-corrector
        if new_code is None:
            det = _deterministic_self_fix(target_rel, current_code, raw_output, changelog_text)
            if det:
                new_code, explanation = det

        if not new_code or (target_rel, _hash_code(new_code)) in seen_hashes:
            attempts.append(
                {
                    "attempt": attempt_num,
                    "target_file": target_rel,
                    "status": "no_novel_fix",
                    "explanation": "No novel valid correction could be produced (preventing duplicate patch loop).",
                    "test_result": current_test,
                }
            )
            break

        seen_hashes.add((target_rel, _hash_code(new_code)))

        # Validate AST & safety
        candidate_patch = PatchItem(
            id=f"fix-{attempt_num}",
            file_path=target_rel,
            original_code=current_code,
            modified_code=new_code,
            unified_diff=generate_unified_diff(target_rel, current_code, new_code),
            explanation=explanation,
            evidence="Self-correction from pytest failure output",
            status="approved",
        )
        ok, val_msg = validate_patch(workspace_dir, candidate_patch, allowed_files=set(patched_files))
        if not ok:
            attempts.append(
                {
                    "attempt": attempt_num,
                    "target_file": target_rel,
                    "status": "validation_failed",
                    "explanation": f"{explanation} (Validation failed: {val_msg})",
                    "diff": candidate_patch.unified_diff,
                    "test_result": current_test,
                }
            )
            continue

        # Apply fix and rerun pytest
        target_path.write_text(new_code, encoding="utf-8")
        for p in patches:
            if p.file_path == target_rel:
                p.modified_code = new_code
                p.unified_diff = generate_unified_diff(target_rel, p.original_code, new_code)
                p.explanation = f"{p.explanation}; [Self-Correction #{attempt_num}] {explanation}"

        rerun_result = run_tests_in_workspace(workspace_dir)
        attempts.append(
            {
                "attempt": attempt_num,
                "target_file": target_rel,
                "status": "fixed" if rerun_result.get("success") else "still_failing",
                "explanation": explanation,
                "diff": candidate_patch.unified_diff,
                "test_result": rerun_result,
            }
        )
        current_test = rerun_result

        if current_test.get("success"):
            break

    return {
        "final_test_result": current_test,
        "correction_attempts": attempts,
        "patches": patches,
    }
