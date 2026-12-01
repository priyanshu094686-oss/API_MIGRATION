"""Natural-language Chat & Voice Assistant routes with context-aware code fixing."""

import ast
import difflib
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.patch_generator import generate_unified_diff
from app.core.patch_validator import validate_patch
from app.database.db import get_db
from app.database.models import MigrationRecord, RepositoryRecord
from app.llm.provider_manager import ProviderManager
from app.models.schemas import PatchItem

router = APIRouter(prefix="/api/assistant", tags=["Assistant"])


class ChatMessage(BaseModel):
    role: str  # user | assistant
    content: str


class AssistantChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    repository_id: Optional[str] = None
    migration_id: Optional[str] = None
    code_snippet: Optional[str] = None
    provider: Optional[str] = None
    model: Optional[str] = None
    history: List[ChatMessage] = Field(default_factory=list)


class ProposedFix(BaseModel):
    file_path: str
    fixed_code: str
    unified_diff: str
    explanation: str


class AssistantChatResponse(BaseModel):
    reply: str
    provider_used: str
    model_used: str
    proposed_fix: Optional[ProposedFix] = None
    context_summary: Dict[str, Any] = Field(default_factory=dict)


class ApplyFixRequest(BaseModel):
    migration_id: str
    file_path: str
    fixed_code: str
    explanation: str = "Applied via AI Assistant"


def _build_context(
    db: Session,
    repository_id: Optional[str],
    migration_id: Optional[str],
) -> tuple[Dict[str, Any], Optional[MigrationRecord], Optional[RepositoryRecord]]:
    mig: Optional[MigrationRecord] = None
    repo: Optional[RepositoryRecord] = None

    if migration_id:
        mig = db.query(MigrationRecord).filter(MigrationRecord.id == migration_id).first()
        if mig:
            repo = db.query(RepositoryRecord).filter(RepositoryRecord.id == mig.repository_id).first()
    elif repository_id:
        repo = db.query(RepositoryRecord).filter(RepositoryRecord.id == repository_id).first()
        if repo:
            mig = (
                db.query(MigrationRecord)
                .filter(MigrationRecord.repository_id == repo.id)
                .order_by(MigrationRecord.created_at.desc())
                .first()
            )

    summary: Dict[str, Any] = {}
    if repo:
        summary["repository_name"] = repo.name
        summary["source_type"] = repo.source_type
        summary["file_count"] = repo.file_count
    if mig:
        summary["migration_id"] = mig.id
        summary["library"] = mig.library
        summary["status"] = mig.status
        summary["confidence_score"] = mig.confidence_score
        summary["confidence_label"] = mig.confidence_label
        summary["regression_status"] = mig.regression_status
        summary["files_analysed"] = mig.files_analysed
        summary["deprecated_calls_detected"] = mig.deprecated_calls_detected
        summary["plan"] = (mig.plan_json or [])[:10]
        summary["patches"] = [
            {
                "file_path": p.get("file_path"),
                "explanation": p.get("explanation"),
                "unified_diff": (p.get("unified_diff") or "")[:1500],
            }
            for p in (mig.patches_json or [])[:5]
        ]
        summary["final_tests"] = mig.final_tests_json or {}
        summary["correction_attempts"] = mig.correction_attempts_json or []

    return summary, mig, repo


def _deterministic_assistant_reply(
    message: str,
    context_summary: Dict[str, Any],
) -> str:
    q = message.lower()
    if not context_summary:
        return (
            "No repository or migration is currently selected. Select a repository or migration above, "
            "or paste a code snippet, and ask me what is wrong, where it was found, whether it is safe, "
            "for alternative solutions, or to fix the code."
        )

    lib = context_summary.get("library", "unknown")
    status = context_summary.get("status", "unknown")
    conf = context_summary.get("confidence_score", 0)
    reg = context_summary.get("regression_status", "INCOMPLETE")
    plan = context_summary.get("plan") or []
    final_tests = context_summary.get("final_tests") or {}

    if any(w in q for w in ("where", "file", "line", "location")):
        if not plan:
            return f"No deprecated API locations were detected in {context_summary.get('repository_name', 'this repo')}."
        locs = "\n".join(
            f"- `{p['file_path']}:{p['line_number']}` — `{p['old_api']}` → `{p.get('proposed_new_api') or 'MANUAL'}`"
            for p in plan
        )
        return f"Deprecated APIs were found at:\n{locs}"

    if any(w in q for w in ("good", "safe", "ok", "quality", "trust", "confidence")):
        return (
            f"Migration status is **{status}** for `{lib}` with Confidence **{conf}/100** "
            f"and Regression Guardian **{reg}**. "
            + (
                "All executed tests passed."
                if final_tests.get("success")
                else "Tests either failed, were blocked, or were not found — please review the diff manually."
            )
        )

    if any(w in q for w in ("problem", "error", "fail", "wrong", "issue")):
        failures = final_tests.get("failure_details") or []
        if failures:
            return "Detected test/execution issues:\n" + "\n".join(f"- {f}" for f in failures[:6])
        if plan:
            return f"Found {len(plan)} deprecated API usage(s) for `{lib}`:\n" + "\n".join(
                f"- `{p['file_path']}:{p['line_number']}`: {p.get('reason', '')}" for p in plan[:5]
            )
        return f"No critical errors recorded; current migration status is `{status}`."

    return (
        f"Context loaded for **{context_summary.get('repository_name', 'repository')}** "
        f"(Library: `{lib}`, Status: `{status}`, Confidence: `{conf}/100`, Regression: `{reg}`). "
        "Connect an AI provider (Ollama/Gemini/Groq) in Settings for full natural-language Q&A, alternatives, and code fixes."
    )


@router.post("/chat", response_model=AssistantChatResponse)
def assistant_chat(req: AssistantChatRequest, db: Session = Depends(get_db)):
    """Natural-language Chat & Voice Assistant backed by real MigrationIQ context + LLM."""
    context_summary, mig, repo = _build_context(db, req.repository_id, req.migration_id)
    pm = ProviderManager(db)
    runtime_cfg = pm._get_runtime_config()
    chosen_provider = (req.provider or runtime_cfg.get("default_provider") or "ollama").lower()
    provider = pm.get_provider(chosen_provider, req.model)

    # Read original file snippet if migration has patches so LLM can propose real fixes
    workspace_files_context = ""
    if mig and mig.workspace_path and Path(mig.workspace_path).exists():
        ws = Path(mig.workspace_path)
        for p in (mig.patches_json or [])[:2]:
            fp = p.get("file_path")
            if fp and (ws / fp).exists():
                code = (ws / fp).read_text(encoding="utf-8", errors="replace")[:3000]
                workspace_files_context += f"\n--- File: {fp} ---\n{code}\n"

    if provider is None:
        return AssistantChatResponse(
            reply=_deterministic_assistant_reply(req.message, context_summary),
            provider_used="deterministic",
            model_used="rule-based",
            context_summary=context_summary,
        )

    history_text = "\n".join(f"{m.role.upper()}: {m.content}" for m in req.history[-6:])
    prompt = (
        "You are MigrationIQ Assistant, a senior software & API migration engineer.\n"
        "Answer the user's question clearly in plain, helpful language.\n"
        "You can explain what the problem is, where it was found (file & line), how to resolve it, "
        "whether the migration is good/safe, suggest alternative solutions, and fix code when asked.\n"
        "ONLY cite files, line numbers, and test results present in the context below. Never invent facts.\n\n"
        f"Migration Context JSON:\n{json.dumps(context_summary, default=str)[:4500]}\n"
        f"{workspace_files_context}\n"
        + (f"User Code Snippet:\n```\n{req.code_snippet[:3000]}\n```\n" if req.code_snippet else "")
        + (f"Recent Conversation:\n{history_text}\n" if history_text else "")
        + f"\nUser Question: {req.message}\n\n"
        'Return ONLY a JSON object: {"reply": "clear markdown answer", '
        '"proposed_fix": {"file_path": "str", "fixed_code": "full updated file content", "explanation": "str"} | null}'
    )

    try:
        res = provider.generate_structured(
            prompt,
            system_prompt="Respond strictly with valid JSON containing `reply` and optional `proposed_fix`.",
        )
        reply = str(res.get("reply") or "").strip() or _deterministic_assistant_reply(req.message, context_summary)
        raw_fix = res.get("proposed_fix")
        proposed_fix: Optional[ProposedFix] = None

        if isinstance(raw_fix, dict) and raw_fix.get("fixed_code"):
            fp = str(raw_fix.get("file_path") or "snippet.py")
            fixed_code = str(raw_fix["fixed_code"])
            orig_code = req.code_snippet or ""
            if mig and mig.workspace_path and (Path(mig.workspace_path) / fp).exists():
                orig_code = (Path(mig.workspace_path) / fp).read_text(encoding="utf-8", errors="replace")
            proposed_fix = ProposedFix(
                file_path=fp,
                fixed_code=fixed_code,
                unified_diff=generate_unified_diff(fp, orig_code, fixed_code),
                explanation=str(raw_fix.get("explanation") or "AI-proposed fix"),
            )

        return AssistantChatResponse(
            reply=reply,
            provider_used=provider.provider_name,
            model_used=str(provider.model or ""),
            proposed_fix=proposed_fix,
            context_summary=context_summary,
        )
    except Exception:
        # Fallback to plain text if structured JSON parsing failed, or deterministic summary
        try:
            plain = provider.generate_text(
                f"Context: {json.dumps(context_summary, default=str)[:3000]}\n\nUser: {req.message}"
            )
            if plain.strip():
                return AssistantChatResponse(
                    reply=plain.strip(),
                    provider_used=provider.provider_name,
                    model_used=str(provider.model or ""),
                    context_summary=context_summary,
                )
        except Exception:
            pass

        return AssistantChatResponse(
            reply=_deterministic_assistant_reply(req.message, context_summary),
            provider_used="deterministic",
            model_used="fallback",
            context_summary=context_summary,
        )


@router.post("/apply-fix")
def apply_assistant_fix(req: ApplyFixRequest, db: Session = Depends(get_db)):
    """Validate and apply an assistant-proposed code fix to an isolated migration workspace."""
    mig = db.query(MigrationRecord).filter(MigrationRecord.id == req.migration_id).first()
    if not mig or not mig.workspace_path:
        raise HTTPException(status_code=404, detail="Migration workspace not found.")

    ws = Path(mig.workspace_path)
    target = ws / req.file_path
    orig_code = target.read_text(encoding="utf-8", errors="replace") if target.exists() else ""

    patch = PatchItem(
        id="assistant-fix",
        file_path=req.file_path,
        original_code=orig_code,
        modified_code=req.fixed_code,
        unified_diff=generate_unified_diff(req.file_path, orig_code, req.fixed_code),
        explanation=req.explanation,
        evidence="Applied from AI Chat & Voice Assistant",
        status="approved",
    )

    ok, msg = validate_patch(ws, patch)
    if not ok:
        raise HTTPException(status_code=400, detail=msg)

    target.write_text(req.fixed_code, encoding="utf-8")
    patches = list(mig.patches_json or [])
    patches.append(patch.model_dump())
    mig.patches_json = patches
    db.commit()

    return {
        "applied": True,
        "file_path": req.file_path,
        "unified_diff": patch.unified_diff,
        "message": f"Validated and applied fix to `{req.file_path}` in isolated workspace.",
    }
