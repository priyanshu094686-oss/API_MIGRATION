"""Python AST-based code scanner for detecting deprecated API calls, imports, and parameters."""

import ast
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.models.schemas import ChangelogChange, DetectedCall
from app.security.validator import should_ignore_relpath


def _get_dotted_name(node: ast.AST) -> Optional[str]:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = _get_dotted_name(node.value)
        return f"{parent}.{node.attr}" if parent else node.attr
    if isinstance(node, ast.Call):
        return _get_dotted_name(node.func)
    return None


class _ASTFileVisitor(ast.NodeVisitor):
    def __init__(self, rel_path: str, source_lines: List[str], changes: List[ChangelogChange]):
        self.rel_path = rel_path
        self.source_lines = source_lines
        self.changes = changes
        self.imports: List[str] = []
        self.detected: List[DetectedCall] = []
        self._class_stack: List[str] = []
        self._func_stack: List[str] = []

    def _snippet(self, start_line: int, end_line: int) -> str:
        s = max(0, start_line - 1)
        e = min(len(self.source_lines), end_line)
        return "\n".join(self.source_lines[s:e])

    def _match_change(self, symbol: str, is_import: bool = False) -> Optional[ChangelogChange]:
        if not symbol:
            return None
        for ch in self.changes:
            if not is_import and ch.change_type == "import_changed":
                continue
            if symbol == ch.old_api:
                return ch
            # Match trailing method/attribute (e.g., client.old_method matches self.client.old_method or sdk.old_method)
            if "." in ch.old_api:
                old_tail = ch.old_api.split(".")[-1]
                if symbol.endswith(f".{old_tail}") or symbol == old_tail:
                    return ch
        return None

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self._class_stack.append(node.name)
        self.generic_visit(node)
        self._class_stack.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._func_stack.append(node.name)
        self.generic_visit(node)
        self._func_stack.pop()

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._func_stack.append(node.name)
        self.generic_visit(node)
        self._func_stack.pop()

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            self.imports.append(alias.name)
            ch = self._match_change(alias.name, is_import=True)
            if ch:
                self.detected.append(
                    DetectedCall(
                        id=str(uuid.uuid4())[:8],
                        file_path=self.rel_path,
                        line_number=node.lineno,
                        col_offset=node.col_offset,
                        end_line_number=getattr(node, "end_lineno", node.lineno),
                        call_type="import",
                        old_api=ch.old_api,
                        new_api=ch.new_api,
                        suggested_new_api=ch.new_api,
                        containing_function=self._func_stack[-1] if self._func_stack else None,
                        containing_class=self._class_stack[-1] if self._class_stack else None,
                        code_snippet=self._snippet(node.lineno, getattr(node, "end_lineno", node.lineno)),
                        evidence=ch.evidence,
                        safe_to_transform=ch.new_api is not None,
                        notes=ch.description,
                    )
                )
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        mod = node.module or ""
        if mod:
            self.imports.append(mod)
        for alias in node.names:
            full_name = f"{mod}.{alias.name}" if mod else alias.name
            self.imports.append(full_name)
            ch = (
                self._match_change(full_name, is_import=True)
                or self._match_change(mod, is_import=True)
                or self._match_change(alias.name, is_import=True)
            )
            if ch:
                self.detected.append(
                    DetectedCall(
                        id=str(uuid.uuid4())[:8],
                        file_path=self.rel_path,
                        line_number=node.lineno,
                        col_offset=node.col_offset,
                        end_line_number=getattr(node, "end_lineno", node.lineno),
                        call_type="import",
                        old_api=ch.old_api,
                        new_api=ch.new_api,
                        suggested_new_api=ch.new_api,
                        containing_function=self._func_stack[-1] if self._func_stack else None,
                        containing_class=self._class_stack[-1] if self._class_stack else None,
                        code_snippet=self._snippet(node.lineno, getattr(node, "end_lineno", node.lineno)),
                        evidence=ch.evidence,
                        safe_to_transform=ch.new_api is not None,
                        notes=ch.description,
                    )
                )
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        dotted = _get_dotted_name(node.func)
        ch = self._match_change(dotted or "")
        if ch:
            kw_names = [kw.arg for kw in node.keywords if kw.arg]
            param_changes = {k: v for k, v in ch.param_renames.items() if k in kw_names or not kw_names}
            call_type = "attribute_call" if isinstance(node.func, ast.Attribute) else "function_call"
            safe = ch.new_api is not None and ch.change_type != "removed"
            notes = ch.description
            if ch.change_type == "removed":
                notes = f"API removed in new version; manual review required. {notes}".strip()

            self.detected.append(
                DetectedCall(
                    id=str(uuid.uuid4())[:8],
                    file_path=self.rel_path,
                    line_number=node.lineno,
                    col_offset=node.col_offset,
                    end_line_number=getattr(node, "end_lineno", node.lineno),
                    call_type=call_type,
                    old_api=dotted or ch.old_api,
                    new_api=ch.new_api,
                    suggested_new_api=ch.new_api,
                    param_changes=param_changes or dict(ch.param_renames),
                    containing_function=self._func_stack[-1] if self._func_stack else None,
                    containing_class=self._class_stack[-1] if self._class_stack else None,
                    code_snippet=self._snippet(node.lineno, getattr(node, "end_lineno", node.lineno)),
                    evidence=ch.evidence,
                    safe_to_transform=safe,
                    notes=notes,
                )
            )
        self.generic_visit(node)


def scan_repository(
    repo_dir: Path,
    changes: Optional[List[ChangelogChange]] = None,
) -> Dict[str, Any]:
    """Scan all Python files in repo_dir using Python AST."""
    changes = changes or []
    files_analysed = 0
    syntax_errors: List[Dict[str, Any]] = []
    all_detected: List[DetectedCall] = []
    imports_map: Dict[str, List[str]] = {}

    for py_file in sorted(repo_dir.rglob("*.py")):
        rel_path = py_file.relative_to(repo_dir).as_posix()
        if should_ignore_relpath(rel_path):
            continue

        files_analysed += 1
        try:
            source = py_file.read_text(encoding="utf-8", errors="replace")
            tree = ast.parse(source, filename=rel_path)
        except SyntaxError as exc:
            syntax_errors.append(
                {
                    "file_path": rel_path,
                    "line": exc.lineno or 0,
                    "message": str(exc.msg),
                }
            )
            continue

        visitor = _ASTFileVisitor(rel_path, source.splitlines(), changes)
        visitor.visit(tree)
        imports_map[rel_path] = sorted(set(visitor.imports))
        all_detected.extend(visitor.detected)

    return {
        "files_analysed": files_analysed,
        "syntax_errors": syntax_errors,
        "detected_calls": [d.model_dump() for d in all_detected],
        "imports_map": imports_map,
    }
