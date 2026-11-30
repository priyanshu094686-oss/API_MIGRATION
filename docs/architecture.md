# MigrationIQ Architecture

## Strict Separation
- `frontend/` contains only React UI, routing, state, and HTTP/WebSocket API calls (`src/services/api.js`).
- `backend/` contains all FastAPI endpoints, AST/LibCST analysis, LLM providers, SQLite persistence, sandboxed Pytest execution, and report generation.

## Backend Pipeline (`backend/app/core/migration_engine.py`)
1. `rollback_manager.create_isolated_workspace`: Copies the ingested repository into `workspaces/mig_<id>/`.
2. `changelog_parser.analyse_changelog`: Extracts structured `ChangelogChange` rules with evidence.
3. `ast_analyzer.scan_repository`: Walks `.py` files with Python `ast.NodeVisitor`, recording line numbers, containing functions/classes, imports, and syntax errors.
4. `dependency_analyzer.build_dependency_graph`: Computes static import edges, downstream modules, and impact rating (`LOW`–`CRITICAL`).
5. `migration_planner.generate_migration_plan`: Builds a reviewable plan with risk and confidence ratings.
6. `test_runner.run_tests_in_workspace`: Runs baseline `pytest` before patching.
7. `patch_generator.generate_patches_for_workspace`: Applies `LibCST` transformations (preserving comments/whitespace) and optional LLM patches.
8. `patch_validator.validate_patch`: Enforces path boundaries and `ast.parse()` syntax validity.
9. `self_corrector.run_self_correction_loop`: Iteratively inspects `pytest` failures, generates novel fixes, validates AST, and reruns `pytest` (max 3 attempts).
10. `regression_guardian` + `confidence_engine` + `report_generator`: Computes final safety verdict, 0–100 score, and `.md`/`.pdf` reports.
