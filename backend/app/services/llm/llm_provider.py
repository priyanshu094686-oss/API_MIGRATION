"""MigrationIQ LLM provider service combining deterministic AST/changelog analysis with Ollama Qwen."""

import ast
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.core.ast_analyzer import scan_repository
from app.core.changelog_parser import parse_changelog_deterministic
from app.models.schemas import ChangelogChange
from app.services.llm.ollama_client import OllamaClient, OllamaClientError


def _verify_suggestion_against_changelog(
    suggested_replacement: str,
    changelog_changes: List[Dict[str, Any]],
    changelog_content: str,
) -> Dict[str, Any]:
    """
    Independently verify an LLM replacement suggestion against parsed changelog rules
    and raw changelog text. Never trust an unverified LLM replacement as confirmed.
    """
    if not suggested_replacement:
        return {"verified": False, "evidence": [], "note": "No replacement provided."}

    matched_evidence: List[str] = []
    for ch in changelog_changes:
        new_api = (ch.get("new_api") or "").strip()
        old_api = (ch.get("old_api") or "").strip()
        if new_api and (new_api in suggested_replacement or new_api.split(".")[-1] in suggested_replacement):
            ev = ch.get("evidence") or f"{old_api} -> {new_api}"
            matched_evidence.append(ev)

    if matched_evidence:
        return {
            "verified": True,
            "evidence": matched_evidence,
            "note": "Replacement verified against documented changelog rules.",
        }

    # Check raw changelog text for the suggested symbol
    token = suggested_replacement.strip().split("(")[0].split(".")[-1]
    if token and len(token) >= 3 and token in changelog_content:
        return {
            "verified": True,
            "evidence": [f"Found `{token}` in provided changelog text."],
            "note": "Replacement symbol found in changelog text.",
        }

    return {
        "verified": False,
        "evidence": [],
        "note": "unverified AI suggestion: replacement not found in changelog evidence.",
    }


class MigrationLLMProvider:
    """Orchestrates deterministic Python AST + changelog validation with Ollama Qwen."""

    def __init__(self, client: Optional[OllamaClient] = None):
        self.client = client or OllamaClient()

    def health(self) -> Dict[str, Any]:
        return self.client.check_health()

    def analyze_migration(
        self,
        source_code: str,
        changelog_content: str,
        language: str = "python",
        migration_context: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        1. Deterministically parse changelog & scan source with Python AST.
        2. Send AST findings + source + changelog to Qwen via /api/chat.
        3. Independently validate Qwen's suggestions against changelog evidence.
        """
        parsed_cl = parse_changelog_deterministic(changelog_content)
        changes = [ChangelogChange(**c) for c in parsed_cl.get("changes", [])]

        ast_findings: List[Dict[str, Any]] = []
        syntax_errors: List[Dict[str, Any]] = []
        if language.lower() == "python":
            with tempfile.TemporaryDirectory() as tmpdir:
                tmp_file = Path(tmpdir) / "snippet.py"
                tmp_file.write_text(source_code, encoding="utf-8")
                scan_res = scan_repository(Path(tmpdir), changes)
                ast_findings = scan_res["detected_calls"]
                syntax_errors = scan_res["syntax_errors"]

        ast_context_lines = [
            f"- Line {f['line_number']} in {f.get('containing_function') or '<module>'}: "
            f"{f['old_api']} -> {f.get('new_api') or 'UNKNOWN'} (Evidence: {f.get('evidence', '')})"
            for f in ast_findings
        ]
        ast_summary = "\n".join(ast_context_lines) if ast_context_lines else "No AST matches found."

        prompt = (
            "You are a Python API migration assistant.\n"
            f"Language: {language}\n"
            f"Context: {migration_context or 'Standard API migration'}\n\n"
            f"Deterministic AST Findings:\n{ast_summary}\n\n"
            f"Changelog:\n{changelog_content[:4000]}\n\n"
            f"Source Code:\n```{language}\n{source_code[:4000]}\n```\n\n"
            "Return ONLY a JSON object with keys:\n"
            '- "detected_deprecated_apis": list of strings\n'
            '- "explanation": concise explanation of what is deprecated\n'
            '- "suggested_replacement": concrete replacement code or API name\n'
            '- "migration_reasoning": step-by-step reasoning\n'
            '- "confidence_estimate": number between 0 and 100\n'
            '- "changelog_evidence": list of exact evidence strings from the changelog\n'
        )

        llm_error: Optional[str] = None
        ai_data: Dict[str, Any] = {}
        try:
            ai_data = self.client.chat_json(
                prompt=prompt,
                system_prompt="Respond strictly with valid JSON. Never invent undocumented API names.",
            )
        except OllamaClientError as exc:
            llm_error = exc.message

        # Merge deterministic AST findings with AI explanation, never letting AI override AST evidence
        ast_old_apis = [f["old_api"] for f in ast_findings]
        ai_apis = ai_data.get("detected_deprecated_apis") or []
        detected_apis = list(dict.fromkeys(ast_old_apis + [str(a) for a in ai_apis]))

        suggested = str(ai_data.get("suggested_replacement") or "")
        if not suggested and ast_findings:
            suggested = ", ".join(
                f"{f['old_api']} -> {f['new_api']}" for f in ast_findings if f.get("new_api")
            )

        evidence_check = _verify_suggestion_against_changelog(
            suggested_replacement=suggested,
            changelog_changes=parsed_cl.get("changes", []),
            changelog_content=changelog_content,
        )

        ast_evidence = [f["evidence"] for f in ast_findings if f.get("evidence")]
        ai_evidence = [str(e) for e in (ai_data.get("changelog_evidence") or []) if str(e).strip()]
        combined_evidence = list(dict.fromkeys(ast_evidence + evidence_check["evidence"] + ai_evidence))

        # Calibrate confidence conservatively: unverified suggestions cannot score high
        raw_conf = ai_data.get("confidence_estimate", 0)
        try:
            conf_val = float(raw_conf)
        except (TypeError, ValueError):
            conf_val = 0.0

        if syntax_errors:
            conf_val = min(conf_val, 35.0)
        elif not evidence_check["verified"]:
            conf_val = min(conf_val or 40.0, 50.0)
        elif ast_findings and evidence_check["verified"]:
            conf_val = max(conf_val, 80.0)
        conf_val = round(max(0.0, min(100.0, conf_val)), 1)

        reasoning = str(ai_data.get("migration_reasoning") or "")
        if not evidence_check["verified"] and suggested:
            reasoning = f"[unverified AI suggestion] {reasoning}".strip()
        if llm_error:
            reasoning = f"Ollama unavailable ({llm_error}); deterministic AST analysis used. {reasoning}".strip()

        return {
            "model": self.client.model,
            "detected_deprecated_apis": detected_apis,
            "explanation": str(
                ai_data.get("explanation")
                or (f"AST detected {len(ast_findings)} deprecated usage(s)." if ast_findings else "No deprecated APIs detected.")
            ),
            "suggested_replacement": suggested,
            "migration_reasoning": reasoning,
            "confidence_estimate": conf_val,
            "changelog_evidence": combined_evidence,
            "evidence_verified": evidence_check["verified"],
            "ast_findings": ast_findings,
            "syntax_errors": syntax_errors,
            "llm_error": llm_error,
        }

    def explain_failure(
        self,
        failed_test_output: str,
        relevant_source_code: str,
        migration_context: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Ask Ollama Qwen to explain a failed post-migration test and suggest a fix."""
        # Check source syntax deterministically first
        syntax_note = ""
        try:
            ast.parse(relevant_source_code)
        except SyntaxError as exc:
            syntax_note = f"SyntaxError at line {exc.lineno}: {exc.msg}"

        prompt = (
            "You are a senior Python debugging engineer.\n"
            f"Migration Context: {migration_context or 'Post-migration pytest failure'}\n"
            f"Deterministic Syntax Check: {syntax_note or 'Valid Python syntax'}\n\n"
            f"Failed Test Output:\n```\n{failed_test_output[:4000]}\n```\n\n"
            f"Relevant Source Code:\n```python\n{relevant_source_code[:4000]}\n```\n\n"
            "Return ONLY a JSON object with keys:\n"
            '- "failure_explanation": clear explanation of why the test failed\n'
            '- "likely_cause": root cause in the migrated code\n'
            '- "suggested_correction": concrete code fix\n'
            '- "recommended_next_action": next verification step\n'
        )

        ai_data = self.client.chat_json(
            prompt=prompt,
            system_prompt="Respond strictly with valid JSON.",
        )

        return {
            "model": self.client.model,
            "failure_explanation": str(ai_data.get("failure_explanation") or "Test failure analysed."),
            "likely_cause": str(ai_data.get("likely_cause") or syntax_note or "API signature or return-type mismatch."),
            "suggested_correction": str(ai_data.get("suggested_correction") or ""),
            "recommended_next_action": str(
                ai_data.get("recommended_next_action") or "Validate AST syntax and rerun pytest in sandbox."
            ),
        }
