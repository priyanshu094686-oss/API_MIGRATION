"""Pydantic schemas for MigrationIQ API."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ChangelogChange(BaseModel):
    old_api: str
    new_api: Optional[str] = None
    change_type: str = "renamed"  # renamed | removed | parameter_changed | import_changed | behavioral | deprecated
    breaking: bool = True
    description: str = ""
    evidence: str = ""
    param_renames: Dict[str, str] = Field(default_factory=dict)
    verified: bool = True
    confidence: float = 1.0


class ChangelogAnalyseRequest(BaseModel):
    changelog_text: Optional[str] = None
    doc_url: Optional[str] = None
    library: Optional[str] = None
    old_version: Optional[str] = None
    new_version: Optional[str] = None
    provider: Optional[str] = None
    model: Optional[str] = None


class ChangelogAnalyseResponse(BaseModel):
    changelog_id: str
    library: str
    old_version: Optional[str] = None
    new_version: Optional[str] = None
    changes: List[ChangelogChange] = Field(default_factory=list)
    summary: str = ""


class GitHubRepoRequest(BaseModel):
    repo_url: str
    branch: Optional[str] = None
    token: Optional[str] = None


class RepositoryResponse(BaseModel):
    repository_id: str
    name: str
    source_type: str
    source_url: Optional[str] = None
    file_count: int
    python_file_count: int
    tree: List[Dict[str, Any]] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: Optional[datetime] = None


class ScanRequest(BaseModel):
    repository_id: str
    changelog_id: Optional[str] = None
    changes: Optional[List[ChangelogChange]] = None


class DetectedCall(BaseModel):
    id: str
    file_path: str
    line_number: int
    col_offset: int = 0
    end_line_number: int = 0
    call_type: str  # function_call | attribute_call | import | class_instantiation
    old_api: str
    new_api: Optional[str] = None
    suggested_new_api: Optional[str] = None
    param_changes: Dict[str, str] = Field(default_factory=dict)
    containing_function: Optional[str] = None
    containing_class: Optional[str] = None
    code_snippet: str = ""
    evidence: str = ""
    safe_to_transform: bool = True
    notes: str = ""


class ScanResponse(BaseModel):
    repository_id: str
    files_analysed: int
    syntax_errors: List[Dict[str, Any]] = Field(default_factory=list)
    detected_calls: List[DetectedCall] = Field(default_factory=list)
    imports_map: Dict[str, List[str]] = Field(default_factory=dict)
    dependency_graph: Dict[str, Any] = Field(default_factory=dict)


class MigrationPlanItem(BaseModel):
    id: str
    file_path: str
    line_number: int
    old_api: str
    proposed_new_api: Optional[str] = None
    reason: str
    changelog_evidence: str
    risk_rating: str = "MEDIUM"  # LOW | MEDIUM | HIGH | CRITICAL
    confidence_score: float = 85.0
    needs_human_review: bool = False
    safe_to_transform: bool = True


class MigrationPlanRequest(BaseModel):
    repository_id: str
    changelog_id: str


class MigrationPlanResponse(BaseModel):
    repository_id: str
    changelog_id: str
    library: str
    plan_items: List[MigrationPlanItem] = Field(default_factory=list)
    impact_rating: str = "LOW"
    summary: Dict[str, Any] = Field(default_factory=dict)


class MigrationStartRequest(BaseModel):
    repository_id: str
    changelog_id: str
    provider: str = "deterministic"
    model: Optional[str] = None
    max_retries: int = 3
    run_tests: bool = True
    approved_plan_ids: Optional[List[str]] = None


class PatchItem(BaseModel):
    id: str
    file_path: str
    original_code: str
    modified_code: str
    unified_diff: str
    explanation: str
    evidence: str
    line_numbers: List[int] = Field(default_factory=list)
    status: str = "pending"  # pending | approved | rejected
    validated: bool = True
    validation_error: Optional[str] = None


class ApprovePatchesRequest(BaseModel):
    approved_patch_ids: Optional[List[str]] = None
    rejected_patch_ids: Optional[List[str]] = None
    apply_to_workspace: bool = True


class TestRunRequest(BaseModel):
    repository_id: Optional[str] = None
    migration_id: Optional[str] = None


class ProviderTestRequest(BaseModel):
    provider: str
    model: Optional[str] = None
    api_key: Optional[str] = None
    base_url: Optional[str] = None


class SettingsUpdateRequest(BaseModel):
    default_provider: Optional[str] = None
    gemini_model: Optional[str] = None
    groq_model: Optional[str] = None
    ollama_model: Optional[str] = None
    ollama_base_url: Optional[str] = None
    gemini_api_key: Optional[str] = None
    groq_api_key: Optional[str] = None
    max_migration_retries: Optional[int] = None
