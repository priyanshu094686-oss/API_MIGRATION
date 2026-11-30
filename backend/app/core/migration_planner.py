"""Generates a structured, reviewable migration plan before modifying any files."""

import uuid
from typing import Any, Dict, List

from app.models.schemas import MigrationPlanItem


def generate_migration_plan(
    detected_calls: List[Dict[str, Any]],
    dependency_graph: Dict[str, Any],
) -> Dict[str, Any]:
    """Create a MigrationPlanItem for each detected deprecated API usage."""
    plan_items: List[MigrationPlanItem] = []

    for call in detected_calls:
        safe = bool(call.get("safe_to_transform", True))
        suggested = call.get("suggested_new_api")
        param_changes = call.get("param_changes") or {}

        if not safe or not suggested:
            risk = "HIGH"
            confidence = 45.0
            needs_review = True
        elif param_changes:
            risk = "MEDIUM"
            confidence = 82.0
            needs_review = False
        else:
            risk = "LOW"
            confidence = 94.0
            needs_review = False

        reason = call.get("notes") or (
            f"Replace `{call['old_api']}` with `{suggested}`"
            if suggested
            else f"`{call['old_api']}` is deprecated/removed and requires manual review."
        )
        if param_changes:
            renames_str = ", ".join(f"{k}->{v}" for k, v in param_changes.items())
            reason += f" (Parameter updates: {renames_str})"

        plan_items.append(
            MigrationPlanItem(
                id=call.get("id") or str(uuid.uuid4())[:8],
                file_path=call["file_path"],
                line_number=call["line_number"],
                old_api=call["old_api"],
                proposed_new_api=suggested,
                reason=reason,
                changelog_evidence=call.get("evidence", ""),
                risk_rating=risk,
                confidence_score=confidence,
                needs_human_review=needs_review,
                safe_to_transform=safe,
            )
        )

    return {
        "plan_items": [p.model_dump() for p in plan_items],
        "impact_rating": dependency_graph.get("impact_rating", "LOW"),
        "summary": {
            "total_changes": len(plan_items),
            "auto_patchable": sum(1 for p in plan_items if p.safe_to_transform),
            "needs_human_review": sum(1 for p in plan_items if p.needs_human_review),
        },
    }
