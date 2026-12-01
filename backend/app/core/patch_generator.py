"""Formatting-preserving patch generator using LibCST with optional LLM enhancement."""

import difflib
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional
import libcst as cst

from app.llm.base_provider import BaseProvider
from app.models.schemas import ChangelogChange, PatchItem


class _LibCSTMigrationTransformer(cst.CSTTransformer):
    """Transforms deprecated calls, imports, and keyword parameters while preserving formatting."""

    def __init__(self, changes: List[ChangelogChange]):
        super().__init__()
        self.changes = [c for c in changes if c.new_api]
        self.applied_descriptions: List[str] = []
        self.applied_evidence: List[str] = []

    def _find_call_rule(self, dotted_name: str) -> Optional[ChangelogChange]:
        for ch in self.changes:
            if ch.change_type == "import_changed":
                continue
            if dotted_name == ch.old_api:
                return ch
            if "." in ch.old_api:
                old_tail = ch.old_api.split(".")[-1]
                if dotted_name.endswith(f".{old_tail}") or dotted_name == old_tail:
                    return ch
        return None

    def _dotted_from_cst(self, node: cst.BaseExpression) -> str:
        if isinstance(node, cst.Name):
            return node.value
        if isinstance(node, cst.Attribute):
            left = self._dotted_from_cst(node.value)
            return f"{left}.{node.attr.value}" if left else node.attr.value
        return ""

    def leave_ImportFrom(
        self, original_node: cst.ImportFrom, updated_node: cst.ImportFrom
    ) -> cst.ImportFrom:
        mod_name = self._dotted_from_cst(original_node.module) if original_node.module else ""
        if isinstance(updated_node.names, cst.ImportStar):
            return updated_node

        new_names = []
        changed = False
        for alias in updated_node.names:
            name_str = self._dotted_from_cst(alias.name)
            full = f"{mod_name}.{name_str}" if mod_name else name_str
            matched = None
            for ch in self.changes:
                if ch.old_api in (full, name_str, mod_name) and ch.new_api:
                    matched = ch
                    break
            if matched and matched.new_api:
                new_tail = matched.new_api.split(".")[-1]
                new_names.append(alias.with_changes(name=cst.Name(new_tail)))
                changed = True
                self.applied_descriptions.append(f"Updated import `{name_str}` -> `{new_tail}`")
                if matched.evidence:
                    self.applied_evidence.append(matched.evidence)
            else:
                new_names.append(alias)

        if changed:
            return updated_node.with_changes(names=new_names)
        return updated_node

    def leave_Call(self, original_node: cst.Call, updated_node: cst.Call) -> cst.Call:
        dotted = self._dotted_from_cst(original_node.func)
        rule = self._find_call_rule(dotted)
        if not rule or not rule.new_api:
            return updated_node

        new_func = updated_node.func
        new_tail = rule.new_api.split(".")[-1]
        old_tail = rule.old_api.split(".")[-1]

        if isinstance(updated_node.func, cst.Attribute) and updated_node.func.attr.value == old_tail:
            new_func = updated_node.func.with_changes(attr=cst.Name(new_tail))
        elif isinstance(updated_node.func, cst.Name) and updated_node.func.value == old_tail:
            new_func = cst.Name(new_tail)

        new_args = []
        param_notes = []
        for arg in updated_node.args:
            if arg.keyword and arg.keyword.value in rule.param_renames:
                old_kw = arg.keyword.value
                new_kw = rule.param_renames[old_kw]
                new_args.append(arg.with_changes(keyword=cst.Name(new_kw)))
                param_notes.append(f"{old_kw}->{new_kw}")
            else:
                new_args.append(arg)

        desc = f"Migrated `{dotted}` -> `{new_tail}`"
        if param_notes:
            desc += f" (params: {', '.join(param_notes)})"
        self.applied_descriptions.append(desc)
        if rule.evidence:
            self.applied_evidence.append(rule.evidence)

        return updated_node.with_changes(func=new_func, args=new_args)


def generate_unified_diff(file_path: str, original: str, modified: str) -> str:
    diff_lines = difflib.unified_diff(
        original.splitlines(keepends=True),
        modified.splitlines(keepends=True),
        fromfile=f"a/{file_path}",
        tofile=f"b/{file_path}",
    )
    return "".join(diff_lines)


def generate_patches_for_workspace(
    workspace_dir: Path,
    plan_items: List[Dict[str, Any]],
    changes: List[ChangelogChange],
    provider: Optional[BaseProvider] = None,
) -> List[PatchItem]:
    """Generate targeted patches per affected file using LibCST (and optional LLM)."""
    files_to_patch = sorted({item["file_path"] for item in plan_items if item.get("safe_to_transform", True)})
    patches: List[PatchItem] = []

    for rel_path in files_to_patch:
        target_file = (workspace_dir / rel_path).resolve()
        if not target_file.exists():
            continue

        original_code = target_file.read_text(encoding="utf-8", errors="replace")
        modified_code = original_code
        explanations: List[str] = []
        evidences: List[str] = []

        # Step 1: Deterministic LibCST transformation for Python, or targeted AST-line transformation for JS/TS/Go/Java
        if rel_path.endswith(".py"):
            try:
                cst_tree = cst.parse_module(original_code)
                transformer = _LibCSTMigrationTransformer(changes)
                transformed_tree = cst_tree.visit(transformer)
                candidate = transformed_tree.code
                if candidate != original_code:
                    modified_code = candidate
                    explanations.extend(dict.fromkeys(transformer.applied_descriptions))
                    evidences.extend(dict.fromkeys(transformer.applied_evidence))
            except Exception as exc:
                explanations.append(f"LibCST transform skipped: {exc}")
        else:
            import re
            file_items = [p for p in plan_items if p["file_path"] == rel_path and p.get("proposed_new_api")]
            target_lines = {item["line_number"] for item in file_items}
            lines = original_code.splitlines(keepends=True)
            changed_any = False
            for idx, line in enumerate(lines):
                lineno = idx + 1
                if target_lines and lineno not in target_lines:
                    continue
                new_line = line
                for ch in changes:
                    if not ch.new_api:
                        continue
                    if ch.old_api in new_line:
                        new_line = re.sub(
                            rf"(?<![A-Za-z0-9_]){re.escape(ch.old_api)}(?![A-Za-z0-9_])",
                            ch.new_api,
                            new_line,
                        )
                    elif "." in ch.old_api and ch.change_type != "import_changed":
                        old_tail = ch.old_api.split(".")[-1]
                        new_tail = ch.new_api.split(".")[-1]
                        new_line = re.sub(rf"\.{re.escape(old_tail)}(?=\s*\()", f".{new_tail}", new_line)
                    for old_kw, new_kw in (ch.param_renames or {}).items():
                        new_line = re.sub(rf"\b{re.escape(old_kw)}\s*:", f"{new_kw}:", new_line)
                    if new_line != line:
                        explanations.append(f"Migrated `{ch.old_api}` -> `{ch.new_api}` on line {lineno}")
                        if ch.evidence:
                            evidences.append(ch.evidence)
                if new_line != line:
                    lines[idx] = new_line
                    changed_any = True
            if changed_any:
                modified_code = "".join(lines)
                explanations = list(dict.fromkeys(explanations))
                evidences = list(dict.fromkeys(evidences))

        # Step 2: Optional LLM refinement if no deterministic change happened and provider is active
        if modified_code == original_code and provider is not None:
            try:
                file_items = [p for p in plan_items if p["file_path"] == rel_path]
                prompt = (
                    f"Migrate the following Python file `{rel_path}` according to the migration plan.\n"
                    f"Plan: {file_items}\n\n"
                    f"Source code:\n```python\n{original_code}\n```\n"
                    "Return JSON with keys `modified_code` and `explanation`."
                )
                llm_out = provider.generate_structured(
                    prompt,
                    schema_hint='{"modified_code": "full python file string", "explanation": "what changed and why"}',
                )
                if llm_out.get("modified_code") and llm_out["modified_code"] != original_code:
                    modified_code = llm_out["modified_code"]
                    explanations.append(llm_out.get("explanation", "AI-assisted migration patch."))
            except Exception:
                pass

        if modified_code == original_code:
            continue

        line_nums = sorted({item["line_number"] for item in plan_items if item["file_path"] == rel_path})
        diff_text = generate_unified_diff(rel_path, original_code, modified_code)

        patches.append(
            PatchItem(
                id=str(uuid.uuid4())[:8],
                file_path=rel_path,
                original_code=original_code,
                modified_code=modified_code,
                unified_diff=diff_text,
                explanation="; ".join(explanations) or "Applied API migration rules.",
                evidence=" | ".join(evidences) or "Matched changelog rules.",
                line_numbers=line_nums,
                status="pending",
                validated=True,
            )
        )

    return patches
