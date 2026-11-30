# Security Model

1. **ZIP Validation (`app/security/validator.py`)**: Rejects non-ZIP files, enforces upload & extracted size limits, limits file count, strips symlinks, ignores `.git`/`venv`/`__pycache__`/`node_modules`, and blocks ZipSlip path traversal.
2. **Patch Boundary Enforcement (`app/core/patch_validator.py`)**: Validates every patch path with `validate_safe_path`, restricts writes to planned files inside the isolated workspace, and verifies Python syntax via `ast.parse()`.
3. **Isolated Workspaces (`app/core/rollback_manager.py`)**: Original repositories are preserved read-only; all mutations occur in `workspaces/mig_<id>/`.
4. **Sandboxed Test Execution (`app/security/sandbox.py`)**:
   - When `DOCKER_SANDBOX_ENABLED=true` and Docker is available, tests run inside a non-privileged container with `--network none`, `--memory 512m`, `--cpus 1.0`, `--pids-limit 64`, `--read-only`, and strict timeouts.
   - Otherwise, tests run in a restricted subprocess with host API keys (`GEMINI_API_KEY`, `GROQ_API_KEY`) stripped from the environment and strict execution timeouts.
5. **Secret Hygiene**: API keys and GitHub tokens are never returned to React or persisted in logs.
