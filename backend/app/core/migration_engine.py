"""Orchestrates the end-to-end self-healing migration workflow."""

import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from sqlalchemy.orm import Session

from app.core.ast_analyzer import scan_repository
from app.core.confidence_engine import calculate_confidence_score
from app.core.dependency_analyzer import build_dependency_graph
from app.core.migration_planner import generate_migration_plan
from app.core.patch_generator import generate_patches_for_workspace
from app.core.patch_validator import validate_patch
from app.core.regression_guardian import evaluate_regression
from app.core.report_generator import generate_markdown_report, save_report_files
from app.core.rollback_manager import create_isolated_workspace
from app.core.self_corrector import run_self_correction_loop
from app.core.test_runner import run_tests_in_workspace
from app.database.models import ChangelogRecord, MigrationRecord, ReportRecord, RepositoryRecord
from app.llm.provider_manager import ProviderManager
from app.models.schemas import ChangelogChange


ProgressCallback = Callable[[str, int, str], None]


def execute_migration(
    db: Session,
    migration: MigrationRecord,
    repo: RepositoryRecord,
    changelog: ChangelogRecord,
    provider_name: str = "deterministic",
    model: Optional[str] = None,
    max_retries: int = 3,
    run_tests: bool = True,
    on_progress: Optional[ProgressCallback] = None,
) -> MigrationRecord:
    """Execute the full 9-stage self-healing migration pipeline."""

    def emit(stage: str, pct: int, message: str) -> None:
        migration.current_stage = stage
        migration.progress_percent = pct
        logs = list(migration.logs_json or [])
        logs.append({"stage": stage, "progress": pct, "message": message})
        migration.logs_json = logs
        db.commit()
        if on_progress:
            on_progress(stage, pct, message)

    try:
        migration.status = "running"
        emit("repository_reading", 10, f"Creating isolated workspace for {repo.name}...")
        original_dir = Path(repo.original_path)
        workspace_dir = create_isolated_workspace(original_dir, migration.id)
        migration.workspace_path = str(workspace_dir)

        emit("changelog_analysis", 20, "Loading structured changelog rules...")
        parsed_cl = changelog.parsed_json or {}
        changes = [ChangelogChange(**c) for c in parsed_cl.get("changes", [])]

        emit("ast_scanning", 32, "Scanning Python AST for deprecated APIs and imports...")
        scan_res = scan_repository(workspace_dir, changes)
        migration.files_analysed = scan_res["files_analysed"]
        migration.deprecated_calls_detected = len(scan_res["detected_calls"])

        emit("dependency_analysis", 44, "Building static import dependency graph...")
        dep_graph = build_dependency_graph(scan_res["imports_map"], scan_res["detected_calls"])

        plan_res = generate_migration_plan(scan_res["detected_calls"], dep_graph)
        migration.plan_json = plan_res["plan_items"]

        # Baseline tests before applying patches
        baseline_tests = {"tests_found": False, "total": 0, "passed": 0, "failed": 0, "skipped": 0}
        if run_tests:
            emit("baseline_testing", 52, "Running baseline Pytest suite on original code...")
            baseline_tests = run_tests_in_workspace(workspace_dir)
        migration.baseline_tests_json = baseline_tests

        emit("patch_generation", 62, "Generating LibCST/AI migration patches...")
        pm = ProviderManager(db)
        provider = pm.get_provider(provider_name, model)
        patches = generate_patches_for_workspace(workspace_dir, plan_res["plan_items"], changes, provider=provider)

        emit("validation", 70, "Validating patch paths and Python AST syntax...")
        allowed_files = {item["file_path"] for item in plan_res["plan_items"]}
        for p in patches:
            ok, msg = validate_patch(workspace_dir, p, allowed_files=allowed_files)
            p.validated = ok
            if not ok:
                p.validation_error = msg
                p.status = "rejected"
            else:
                target_file = (workspace_dir / p.file_path).resolve()
                target_file.write_text(p.modified_code, encoding="utf-8")

        final_tests = baseline_tests
        correction_attempts: List[Dict[str, Any]] = []

        if run_tests:
            emit("test_execution", 80, "Running Pytest on migrated workspace...")
            initial_migrated_tests = run_tests_in_workspace(workspace_dir)
            final_tests = initial_migrated_tests

            if initial_migrated_tests.get("tests_found") and not initial_migrated_tests.get("success"):
                emit("self_correction", 88, "Test failures detected! Running autonomous self-correction loop...")
                sc_res = run_self_correction_loop(
                    workspace_dir=workspace_dir,
                    patches=patches,
                    initial_test_result=initial_migrated_tests,
                    changelog_text=changelog.raw_text,
                    provider=provider,
                    max_retries=max_retries,
                )
                final_tests = sc_res["final_test_result"]
                correction_attempts = sc_res["correction_attempts"]
                patches = sc_res["patches"]

        migration.patches_json = [p.model_dump() for p in patches]
        migration.final_tests_json = final_tests
        migration.correction_attempts_json = correction_attempts

        emit("final_reporting", 95, "Evaluating Regression Guardian and Confidence Score...")
        reg_report = evaluate_regression(baseline_tests, final_tests, scan_res["syntax_errors"])
        conf_res = calculate_confidence_score(
            changes=parsed_cl.get("changes", []),
            detected_calls=scan_res["detected_calls"],
            patches=migration.patches_json,
            final_tests=final_tests,
            regression_report=reg_report,
            syntax_errors=scan_res["syntax_errors"],
        )

        migration.regression_status = reg_report["status"]
        migration.regression_report_json = reg_report
        migration.confidence_score = conf_res["score"]
        migration.confidence_label = conf_res["label"]
        migration.confidence_breakdown = conf_res["factors"]

        # Create downloadable report
        report_id = str(uuid.uuid4())[:12]
        md_content = generate_markdown_report(
            {
                "repository_name": repo.name,
                "library": migration.library,
                "old_version": migration.old_version,
                "new_version": migration.new_version,
                "provider_used": migration.provider_used,
                "files_analysed": migration.files_analysed,
                "deprecated_calls_detected": migration.deprecated_calls_detected,
                "confidence_score": migration.confidence_score,
                "confidence_label": migration.confidence_label,
                "regression_report": reg_report,
                "baseline_tests": baseline_tests,
                "final_tests": final_tests,
                "plan": migration.plan_json,
                "patches": migration.patches_json,
                "correction_attempts": correction_attempts,
                "dependency_graph": dep_graph,
            }
        )
        md_path, pdf_path = save_report_files(report_id, md_content)
        report_rec = ReportRecord(
            id=report_id,
            migration_id=migration.id,
            repository_name=repo.name,
            library=migration.library,
            markdown_content=md_content,
            markdown_path=str(md_path),
            pdf_path=str(pdf_path),
            summary_json={
                "confidence_score": migration.confidence_score,
                "confidence_label": migration.confidence_label,
                "regression_status": migration.regression_status,
                "files_analysed": migration.files_analysed,
                "deprecated_calls": migration.deprecated_calls_detected,
            },
        )
        db.add(report_rec)

        migration.status = "completed" if reg_report["status"] != "FAILED" else "completed_with_warnings"
        emit("completed", 100, f"Migration finished ({migration.confidence_score}/100 — {migration.confidence_label}).")
        return migration

    except Exception as exc:
        migration.status = "failed"
        migration.error_message = str(exc)
        emit("failed", 100, f"Migration failed: {exc}")
        return migration
