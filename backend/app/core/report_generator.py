"""Generates downloadable Markdown and PDF migration reports."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Tuple

from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, Preformatted, SimpleDocTemplate, Spacer

from app.config import get_settings


def generate_markdown_report(migration_data: Dict[str, Any]) -> str:
    """Build a comprehensive, honest Markdown migration report."""
    repo_name = migration_data.get("repository_name", "unknown")
    lib = migration_data.get("library", "unknown")
    old_v = migration_data.get("old_version") or "N/A"
    new_v = migration_data.get("new_version") or "N/A"
    conf = migration_data.get("confidence_score", 0)
    conf_label = migration_data.get("confidence_label", "UNVERIFIED")
    reg = migration_data.get("regression_report", {})
    base_tests = migration_data.get("baseline_tests", {})
    final_tests = migration_data.get("final_tests", {})
    plan = migration_data.get("plan", [])
    patches = migration_data.get("patches", [])
    attempts = migration_data.get("correction_attempts", [])
    dep = migration_data.get("dependency_graph", {})

    lines = [
        f"# MigrationIQ Report — {repo_name}",
        "",
        f"- **Generated:** {datetime.now(timezone.utc).isoformat()}",
        f"- **Library:** `{lib}` (`{old_v}` -> `{new_v}`)",
        f"- **Provider:** `{migration_data.get('provider_used', 'deterministic')}`",
        f"- **Confidence Score:** **{conf}/100 ({conf_label})**",
        f"- **Regression Status:** **{reg.get('status', 'INCOMPLETE')}**",
        "",
        "## 1. Repository & Dependency Impact",
        f"- **Files Analysed:** {migration_data.get('files_analysed', 0)}",
        f"- **Deprecated API Calls Detected:** {migration_data.get('deprecated_calls_detected', 0)}",
        f"- **Impact Rating:** {dep.get('impact_rating', 'LOW')}",
        f"- **High-Impact Modules:** {', '.join(dep.get('high_impact_modules', [])) or 'None'}",
        "",
        "## 2. Migration Plan",
    ]

    if not plan:
        lines.append("No deprecated API calls were planned for migration.")
    else:
        for item in plan:
            review_flag = " [NEEDS HUMAN REVIEW]" if item.get("needs_human_review") else ""
            lines.append(
                f"- `{item['file_path']}:{item['line_number']}` — `{item['old_api']}` -> `{item.get('proposed_new_api') or 'MANUAL'}` "
                f"(Risk: {item.get('risk_rating', 'MEDIUM')}){review_flag}"
            )

    lines.extend(["", "## 3. Automated Testing Summary"])
    if not final_tests.get("tests_found"):
        lines.append("- **Status:** No pytest suite discovered in repository (syntax checks only).")
    else:
        lines.extend(
            [
                f"- **Execution Mode:** `{final_tests.get('execution_mode', 'unknown')}`",
                f"- **Baseline Tests:** {base_tests.get('passed', 0)} passed, {base_tests.get('failed', 0)} failed, {base_tests.get('skipped', 0)} skipped",
                f"- **Final Migrated Tests:** {final_tests.get('passed', 0)} passed, {final_tests.get('failed', 0)} failed, {final_tests.get('skipped', 0)} skipped ({final_tests.get('duration_seconds', 0)}s)",
            ]
        )

    lines.extend(["", "## 4. Self-Correction Loop Attempts"])
    if not attempts:
        lines.append("No self-correction iterations were required.")
    else:
        for att in attempts:
            lines.append(
                f"- **Attempt #{att.get('attempt')}** (`{att.get('target_file', 'N/A')}`): "
                f"**{att.get('status')}** — {att.get('explanation', '')}"
            )

    lines.extend(["", "## 5. Applied Patches & Diffs"])
    if not patches:
        lines.append("No patches were applied.")
    else:
        for p in patches:
            lines.extend(
                [
                    f"### `{p['file_path']}` (Status: {p.get('status', 'pending')})",
                    f"- **Explanation:** {p.get('explanation', '')}",
                    f"- **Evidence:** {p.get('evidence', '')}",
                    "```diff",
                    p.get("unified_diff", ""),
                    "```",
                    "",
                ]
            )

    return "\n".join(lines)


def save_report_files(report_id: str, markdown_content: str) -> Tuple[Path, Path]:
    """Save both .md and .pdf report files to reports_output/."""
    settings = get_settings()
    md_path = settings.REPORTS_DIR / f"report_{report_id}.md"
    pdf_path = settings.REPORTS_DIR / f"report_{report_id}.pdf"

    md_path.write_text(markdown_content, encoding="utf-8")

    # Generate PDF using reportlab
    doc = SimpleDocTemplate(str(pdf_path), pagesize=letter)
    styles = getSampleStyleSheet()
    story = []
    for block in markdown_content.split("\n\n"):
        if block.startswith("```"):
            code_body = "\n".join(block.splitlines()[1:-1])
            story.append(Preformatted(code_body[:3500], styles["Code"]))
        elif block.startswith("# "):
            story.append(Paragraph(block[2:].replace("&", "&amp;").replace("<", "&lt;"), styles["Title"]))
        elif block.startswith("## ") or block.startswith("### "):
            story.append(Paragraph(block.lstrip("# ").replace("&", "&amp;").replace("<", "&lt;"), styles["Heading2"]))
        else:
            safe_txt = block.replace("&", "&amp;").replace("<", "&lt;").replace("\n", "<br/>")
            story.append(Paragraph(safe_txt, styles["BodyText"]))
        story.append(Spacer(1, 6))
    doc.build(story)

    return md_path, pdf_path
