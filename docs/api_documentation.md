# MigrationIQ API Documentation

Interactive OpenAPI documentation is served at `http://localhost:8000/docs`.

## Endpoints
- `GET /health` — Backend health check.
- `POST /api/upload` — Upload a Python `.zip` project.
- `POST /api/repository/demo` — Load the built-in PayFlow SDK v1→v2 demo repository.
- `POST /api/repository/github` — Clone a public/private GitHub repository.
- `GET /api/repositories` / `GET /api/repository/{id}` / `GET /api/repository/{id}/file` — Browse ingested repositories.
- `POST /api/changelog/analyse` / `POST /api/changelog/upload` — Parse changelog text, file, or URL.
- `POST /api/analysis/scan` — Run Python AST scan and dependency graph analysis.
- `POST /api/migration/plan` — Generate reviewable migration plan.
- `POST /api/migration/start` — Start self-healing migration worker.
- `GET /api/migration/{id}/status` — Poll migration stage, tests, self-correction attempts, and confidence.
- `GET /api/migration/{id}/diff` — Retrieve per-file diffs and explanations.
- `POST /api/migration/{id}/approve` — Approve/reject individual patches.
- `POST /api/migration/{id}/rollback` — Restore workspace to original repository snapshot.
- `POST /api/testing/run` — Execute `pytest` in a repository or migration workspace.
- `GET /api/reports` / `GET /api/reports/{id}` / `GET /api/reports/{id}/download?format=md|pdf` — View and download reports.
- `GET /api/settings/providers` / `POST /api/settings/test-provider` / `POST /api/settings/update` — Manage AI providers.
- `WS /ws/migration/{id}` — Real-time migration progress stream.
