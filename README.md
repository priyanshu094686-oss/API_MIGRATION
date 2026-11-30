# MigrationIQ — The Self-Healing API Migration Agent

> **"Don't just update outdated code. Understand the impact, migrate intelligently, test automatically and prove the safety of every change."**

MigrationIQ is a full-stack AI-powered API migration platform that reads API changelogs and Python repositories, detects deprecated API calls using Python's `ast` module, generates formatting-preserving patches with `LibCST` (and optional LLMs: Gemini, Groq, Ollama), runs `pytest` in an isolated workspace, **autonomously self-corrects migration failures**, and produces verifiable Markdown/PDF migration reports.

## Architecture

- **Frontend (`frontend/`)**: React + Vite + Tailwind CSS + Monaco DiffEditor + Recharts + Lucide Icons
- **Backend (`backend/`)**: FastAPI + Pydantic + SQLAlchemy (SQLite) + Python `ast` + `LibCST` + `pytest` + `GitPython` + `ReportLab`
- **AI Providers**: Google Gemini, Groq Cloud, Local Ollama, plus a 100% offline **Deterministic AST/LibCST Engine**

## Core Workflow

1. **READ**: Ingest repository (ZIP upload, GitHub URL, or built-in Demo Project) and parse API changelog.
2. **DETECT**: Scan Python AST for deprecated calls, imports, and parameter renames; build static dependency graph.
3. **PLAN**: Generate a reviewable migration plan with risk ratings and changelog evidence.
4. **PATCH**: Apply targeted, formatting-preserving patches in an isolated workspace (never mutating the original repo).
5. **TEST**: Run baseline and post-migration `pytest` suites.
6. **SELF-CORRECT**: Inspect test failure tracebacks, synthesize corrective patches, validate AST, and rerun `pytest` (up to 3 attempts).
7. **VERIFY & REPORT**: Evaluate Regression Guardian (`SAFE` / `WARNING` / `FAILED`), compute transparent 0–100 Confidence Score, and export Markdown/PDF reports.

## Quick Start

See [docs/setup.md](docs/setup.md) for local setup and [docs/demo_guide.md](docs/demo_guide.md) for the live hackathon walkthrough.
