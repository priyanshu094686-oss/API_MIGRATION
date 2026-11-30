# Hackathon Demo Guide

1. Open **New Migration** (`/migrate`) in the MigrationIQ UI.
2. Click **Load Demo Repository** to ingest `payflow-demo-app` (`PayFlow SDK v1.0 -> v2.0`).
3. Click **Analyse Changelog** (pre-loaded from `CHANGELOG.md`).
4. Select **Deterministic Rule Engine (Offline)** (or Gemini/Groq/Ollama if configured).
5. Click **Run AST & Dependency Scan** to inspect detected calls (`charge_card`, `get_tx_status`) and the static dependency graph.
6. Click **Generate Migration Plan**, then **Execute Migration & Self-Healing Tests**.
7. Watch the live pipeline:
   - Baseline `pytest` passes (2/2).
   - `LibCST` patches `charge_card` → `create_payment` and `get_tx_status` → `fetch_payment_status`.
   - Post-migration `pytest` **fails** with `KeyError: 'tx_id'` because v2.0 returns `transaction_id`.
   - **Self-Correction Loop (Attempt #1)** inspects the `pytest` traceback + `CHANGELOG.md`, patches `response["tx_id"]` → `response["transaction_id"]`, validates AST, and reruns `pytest` → **2/2 PASSED**.
8. Review the Monaco side-by-side diff, Confidence Score, and download the Markdown/PDF report.
