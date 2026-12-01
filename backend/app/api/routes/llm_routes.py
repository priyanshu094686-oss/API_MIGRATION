"""FastAPI routes for Ollama Qwen2.5-Coder integration."""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.llm.llm_provider import MigrationLLMProvider
from app.services.llm.ollama_client import OllamaClientError

router = APIRouter(prefix="/api/llm", tags=["LLM"])


class LLMHealthResponse(BaseModel):
    provider: str
    provider_status: str
    connected: bool
    model: str
    model_available: bool
    available_models: List[str] = Field(default_factory=list)
    message: str


class LLMAnalyzeRequest(BaseModel):
    source_code: str = Field(..., min_length=1)
    changelog_content: str = Field(..., min_length=1)
    language: str = "python"
    migration_context: Optional[str] = None


class LLMAnalyzeResponse(BaseModel):
    model: str
    detected_deprecated_apis: List[str] = Field(default_factory=list)
    explanation: str
    suggested_replacement: str
    migration_reasoning: str
    confidence_estimate: float
    changelog_evidence: List[str] = Field(default_factory=list)
    evidence_verified: bool
    ast_findings: List[Dict[str, Any]] = Field(default_factory=list)
    syntax_errors: List[Dict[str, Any]] = Field(default_factory=list)
    llm_error: Optional[str] = None


class LLMExplainFailureRequest(BaseModel):
    failed_test_output: str = Field(..., min_length=1)
    relevant_source_code: str = Field(..., min_length=1)
    migration_context: Optional[str] = None


class LLMExplainFailureResponse(BaseModel):
    model: str
    failure_explanation: str
    likely_cause: str
    suggested_correction: str
    recommended_next_action: str


@router.get("/health", response_model=LLMHealthResponse)
def llm_health():
    """Check Ollama connection status and whether qwen2.5-coder:1.5b is available."""
    return MigrationLLMProvider().health()


@router.post("/analyze", response_model=LLMAnalyzeResponse)
def llm_analyze(req: LLMAnalyzeRequest):
    """Run Python AST + changelog validation + Ollama Qwen migration analysis."""
    return MigrationLLMProvider().analyze_migration(
        source_code=req.source_code,
        changelog_content=req.changelog_content,
        language=req.language,
        migration_context=req.migration_context,
    )


@router.post("/explain-failure", response_model=LLMExplainFailureResponse)
def llm_explain_failure(req: LLMExplainFailureRequest):
    """Ask Ollama Qwen to explain a failed test and recommend a correction."""
    try:
        return MigrationLLMProvider().explain_failure(
            failed_test_output=req.failed_test_output,
            relevant_source_code=req.relevant_source_code,
            migration_context=req.migration_context,
        )
    except OllamaClientError as exc:
        raise HTTPException(status_code=503, detail=exc.message)
