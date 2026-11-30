"""Changelog parser supporting deterministic Markdown/text extraction and optional LLM enrichment."""

import re
from typing import Any, Dict, List, Optional, Tuple
import httpx

from app.llm.base_provider import BaseProvider
from app.models.schemas import ChangelogChange


def fetch_doc_url(url: str, timeout: int = 10) -> str:
    """Fetch plain text or markdown from a documentation URL safely."""
    if not url.startswith(("http://", "https://")):
        raise ValueError("Documentation URL must start with http:// or https://")
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        resp = client.get(url)
        resp.raise_for_status()
        return resp.text[:100_000]


def _detect_library_and_versions(text: str, library: Optional[str], old_ver: Optional[str], new_ver: Optional[str]) -> Tuple[str, Optional[str], Optional[str]]:
    detected_lib = library or "unknown"
    if detected_lib == "unknown":
        m = re.search(r"(?im)^#\s*([A-Za-z0-9_\-]+)\s+(?:changelog|migration|release)", text)
        if m:
            detected_lib = m.group(1)

    if not old_ver or not new_ver:
        vm = re.search(r"v?(\d+\.\d+(?:\.\d+)?)\s*(?:->|→|to)\s*v?(\d+\.\d+(?:\.\d+)?)", text, re.IGNORECASE)
        if vm:
            old_ver = old_ver or vm.group(1)
            new_ver = new_ver or vm.group(2)

    return detected_lib, old_ver, new_ver


def parse_changelog_deterministic(
    text: str,
    library: Optional[str] = None,
    old_version: Optional[str] = None,
    new_version: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Deterministically parse structured API migration rules from changelog text.
    Supports patterns like:
    - `old_api` -> `new_api`
    - `old_api` renamed to `new_api` / replaced by `new_api`
    - Parameter `old_param` renamed to `new_param`
    - `old_api` removed
    """
    lib, old_v, new_v = _detect_library_and_versions(text, library, old_version, new_version)
    changes: List[ChangelogChange] = []
    seen_keys = set()

    lines = text.splitlines()
    for idx, raw_line in enumerate(lines):
        line = raw_line.strip()
        if not line:
            continue

        # Collect nearby context for evidence
        evidence_lines = [lines[i].strip() for i in range(max(0, idx), min(len(lines), idx + 3)) if lines[i].strip()]
        evidence = " ".join(evidence_lines)

        # Pattern 1: `old_api` -> `new_api` or old_api -> new_api (optionally with param notes)
        arrow_match = re.search(
            r"`?([A-Za-z_][A-Za-z0-9_\.]*)`?\s*(?:->|→|=>)\s*`?([A-Za-z_][A-Za-z0-9_\.]*)`?",
            line,
        )
        if arrow_match:
            old_api, new_api = arrow_match.group(1), arrow_match.group(2)
            # Ignore version arrows like 1.0 -> 2.0 or v1.0 -> v2.0
            if not re.match(r"^v?\d+\.\d+", old_api, re.IGNORECASE) and old_api != new_api:
                param_renames: Dict[str, str] = {}
                # Check same line and next 2 lines for parameter renames
                block = "\n".join(lines[idx : min(len(lines), idx + 4)])
                for pm in re.finditer(
                    r"(?:param(?:eter)?|arg(?:ument)?)\s+`?([A-Za-z_][A-Za-z0-9_]*)`?\s*(?:->|→|renamed to|changed to|to)\s*`?([A-Za-z_][A-Za-z0-9_]*)`?",
                    block,
                    re.IGNORECASE,
                ):
                    param_renames[pm.group(1)] = pm.group(2)

                change_type = "import_changed" if "import" in line.lower() else "renamed"
                if param_renames and old_api.split(".")[-1] == new_api.split(".")[-1]:
                    change_type = "parameter_changed"

                key = (old_api, new_api)
                if key not in seen_keys:
                    seen_keys.add(key)
                    changes.append(
                        ChangelogChange(
                            old_api=old_api,
                            new_api=new_api,
                            change_type=change_type,
                            breaking=True,
                            description=line.lstrip("-*# ").strip(),
                            evidence=evidence,
                            param_renames=param_renames,
                            verified=True,
                            confidence=0.95,
                        )
                    )
                continue

        # Pattern 2: `old_api` renamed to / replaced with / deprecated in favor of `new_api`
        rel_match = re.search(
            r"`([A-Za-z_][A-Za-z0-9_\.]*)`\s+(?:was\s+|is\s+)?(?:renamed\s+to|replaced\s+(?:by|with)|deprecated\s+in\s+favor\s+of|migrated\s+to)\s+`([A-Za-z_][A-Za-z0-9_\.]*)`",
            line,
            re.IGNORECASE,
        )
        if rel_match:
            old_api, new_api = rel_match.group(1), rel_match.group(2)
            key = (old_api, new_api)
            if key not in seen_keys:
                seen_keys.add(key)
                changes.append(
                    ChangelogChange(
                        old_api=old_api,
                        new_api=new_api,
                        change_type="renamed",
                        breaking=True,
                        description=line.lstrip("-*# ").strip(),
                        evidence=evidence,
                        verified=True,
                        confidence=0.95,
                    )
                )
            continue

        # Pattern 3: `old_api` removed / deleted
        rem_match = re.search(
            r"`([A-Za-z_][A-Za-z0-9_\.]*)`\s+(?:was\s+|has\s+been\s+)?(?:removed|deleted)",
            line,
            re.IGNORECASE,
        )
        if rem_match:
            old_api = rem_match.group(1)
            key = (old_api, None)
            if key not in seen_keys:
                seen_keys.add(key)
                changes.append(
                    ChangelogChange(
                        old_api=old_api,
                        new_api=None,
                        change_type="removed",
                        breaking=True,
                        description=line.lstrip("-*# ").strip(),
                        evidence=evidence,
                        verified=True,
                        confidence=0.9,
                    )
                )

    return {
        "library": lib,
        "old_version": old_v,
        "new_version": new_v,
        "changes": [c.model_dump() for c in changes],
        "summary": f"Extracted {len(changes)} documented API change(s) for {lib}.",
    }


def analyse_changelog(
    text: str,
    library: Optional[str] = None,
    old_version: Optional[str] = None,
    new_version: Optional[str] = None,
    provider: Optional[BaseProvider] = None,
) -> Dict[str, Any]:
    """Parse changelog deterministically and optionally enrich with an LLM provider."""
    base = parse_changelog_deterministic(text, library, old_version, new_version)

    if provider is not None:
        try:
            prompt = (
                "Extract breaking API changes from this changelog. "
                "ONLY include changes explicitly supported by the text. Never invent replacement names.\n\n"
                f"Changelog:\n{text[:12000]}"
            )
            schema_hint = (
                '{"library": "str", "old_version": "str|null", "new_version": "str|null", '
                '"changes": [{"old_api": "str", "new_api": "str|null", "change_type": "renamed|removed|parameter_changed|import_changed|behavioral", '
                '"breaking": true, "description": "str", "evidence": "exact quote", "param_renames": {"old": "new"}}]}'
            )
            llm_result = provider.generate_structured(prompt, schema_hint=schema_hint)
            existing_old = {c["old_api"] for c in base["changes"]}
            for item in llm_result.get("changes", []):
                old_api = item.get("old_api")
                if not old_api or old_api in existing_old:
                    continue
                evidence = item.get("evidence", "")
                verified = bool(evidence and evidence[:20].lower() in text.lower())
                base["changes"].append(
                    ChangelogChange(
                        old_api=old_api,
                        new_api=item.get("new_api"),
                        change_type=item.get("change_type", "renamed"),
                        breaking=bool(item.get("breaking", True)),
                        description=item.get("description", ""),
                        evidence=evidence or "AI-extracted from changelog",
                        param_renames=item.get("param_renames") or {},
                        verified=verified,
                        confidence=0.85 if verified else 0.55,
                    ).model_dump()
                )
        except Exception:
            # Deterministic result remains intact if LLM fails
            pass

    return base
