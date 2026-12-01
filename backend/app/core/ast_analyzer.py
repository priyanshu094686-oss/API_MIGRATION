"""Multi-language static code scanner (Python AST + JS/TS/Go/Java structured scanners)."""

import ast
import re
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.models.schemas import ChangelogChange, DetectedCall
from app.security.validator import should_ignore_relpath

SUPPORTED_EXTENSIONS: Dict[str, str] = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".go": "go",
    ".java": "java",
}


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


def _scan_generic_source(
    rel_path: str,
    source: str,
    language: str,
    changes: List[ChangelogChange],
) -> tuple[List[str], List[DetectedCall]]:
    """Structured line-by-line scanner for JS/TS/Go/Java imports and API calls."""
    lines = source.splitlines()
    imports: List[str] = []
    detected: List[DetectedCall] = []
    current_func: Optional[str] = None

    func_re = re.compile(
        r"(?:export\s+)?(?:async\s+)?(?:function\s+([A-Za-z_][A-Za-z0-9_]*)|const\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(?:async\s*)?\(|func\s+(?:\([^)]+\)\s*)?([A-Za-z_][A-Za-z0-9_]*)|(?:public|private|protected)?\s*(?:static\s+)?[A-Za-z0-9_<>\[\]]+\s+([A-Za-z_][A-Za-z0-9_]*)\s*\()"
    )
    js_import_re = re.compile(r"""(?:import\s+.*?\s+from\s+['"]([^'"]+)['"]|require\(\s*['"]([^'"]+)['"]\s*\))""")
    go_import_re = re.compile(r"""^\s*(?:import\s+)?['"]([^'"]+)['"]""")
    java_import_re = re.compile(r"""^\s*import\s+(?:static\s+)?([A-Za-z0-9_.]+)\s*;""")

    for lineno, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith(("//", "/*", "*")):
            continue

        fm = func_re.search(line)
        if fm:
            current_func = next((g for g in fm.groups() if g), current_func)

        # Collect imports
        if language in ("javascript", "typescript"):
            for m in js_import_re.finditer(line):
                imp = m.group(1) or m.group(2)
                if imp:
                    imports.append(imp)
        elif language == "go":
            gm = go_import_re.match(line)
            if gm:
                imports.append(gm.group(1))
        elif language == "java":
            jm = java_import_re.match(line)
            if jm:
                imports.append(jm.group(1))

        # Match changelog rules against imports and calls
        for ch in changes:
            old_api = ch.old_api
            is_import_line = stripped.startswith("import ") or "require(" in line
            if ch.change_type == "import_changed" and not is_import_line:
                continue

            matched = False
            if old_api in line:
                # Ensure word boundary around symbol
                if re.search(rf"(?<![A-Za-z0-9_]){re.escape(old_api)}(?![A-Za-z0-9_])", line):
                    matched = True
            elif "." in old_api and not is_import_line:
                tail = old_api.split(".")[-1]
                if re.search(rf"\.{re.escape(tail)}\s*\(", line):
                    matched = True

            if matched:
                detected.append(
                    DetectedCall(
                        id=str(uuid.uuid4())[:8],
                        file_path=rel_path,
                        line_number=lineno,
                        col_offset=max(0, line.find(old_api)),
                        end_line_number=lineno,
                        call_type="import" if is_import_line else "attribute_call",
                        old_api=old_api,
                        new_api=ch.new_api,
                        suggested_new_api=ch.new_api,
                        param_changes=dict(ch.param_renames),
                        containing_function=current_func,
                        code_snippet=line,
                        evidence=ch.evidence,
                        safe_to_transform=ch.new_api is not None and ch.change_type != "removed",
                        notes=ch.description or f"[{language}] Matched `{old_api}`",
                    )
                )

    return sorted(set(imports)), detected


def scan_repository(
    repo_dir: Path,
    changes: Optional[List[ChangelogChange]] = None,
) -> Dict[str, Any]:
    """Scan Python, JavaScript, TypeScript, Go, and Java files in repo_dir."""
    changes = changes or []
    files_analysed = 0
    syntax_errors: List[Dict[str, Any]] = []
    all_detected: List[DetectedCall] = []
    imports_map: Dict[str, List[str]] = {}
    languages_detected: Dict[str, int] = {}

    for src_file in sorted(repo_dir.rglob("*")):
        if not src_file.is_file():
            continue
        lang = SUPPORTED_EXTENSIONS.get(src_file.suffix.lower())
        if not lang:
            continue

        rel_path = src_file.relative_to(repo_dir).as_posix()
        if should_ignore_relpath(rel_path):
            continue

        files_analysed += 1
        languages_detected[lang] = languages_detected.get(lang, 0) + 1
        source = src_file.read_text(encoding="utf-8", errors="replace")

        if lang == "python":
            try:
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
        else:
            file_imports, file_detected = _scan_generic_source(rel_path, source, lang, changes)
            imports_map[rel_path] = file_imports
            all_detected.extend(file_detected)

    return {
        "files_analysed": files_analysed,
        "languages_detected": languages_detected,
        "syntax_errors": syntax_errors,
        "detected_calls": [d.model_dump() for d in all_detected],
        "imports_map": imports_map,
    }
