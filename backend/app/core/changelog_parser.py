"""Changelog parser supporting structured YAML (no-LLM path) and optional LLM enrichment."""

import re
from typing import Any, Dict, List, Optional, Tuple
import httpx
import yaml

from app.llm.base_provider import BaseProvider
from app.models.schemas import ChangelogChange


def fetch_doc_url(url: str, timeout: int = 10) -> str:
    """Fetch plain text or YAML from a documentation URL safely."""
    if not url.startswith(("http://", "https://")):
        raise ValueError("Documentation URL must start with http:// or https://")
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        resp = client.get(url)
        resp.raise_for_status()
        return resp.text[:100_000]


def parse_yaml_changelog(
    text: str,
    library: Optional[str] = None,
    old_version: Optional[str] = None,
    new_version: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Parse a structured YAML changelog (library, old_version, new_version, changes)."""
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError:
        return None

    if not isinstance(data, dict) or "changes" not in data or not isinstance(data["changes"], list):
        return None

    lib = str(data.get("library") or library or "unknown")
    old_v = str(data["old_version"]) if data.get("old_version") is not None else old_version
    new_v = str(data["new_version"]) if data.get("new_version") is not None else new_version

    changes: List[ChangelogChange] = []
    for item in data["changes"]:
        if not isinstance(item, dict) or not item.get("old_api"):
            continue
        param_renames = item.get("param_renames") or {}
        if not isinstance(param_renames, dict):
            param_renames = {}

        evidence = str(item.get("evidence") or "")
        changes.append(
            ChangelogChange(
                old_api=str(item["old_api"]),
                new_api=str(item["new_api"]) if item.get("new_api") is not None else None,
                change_type=str(item.get("change_type") or "renamed"),
                breaking=bool(item.get("breaking", True)),
                description=str(item.get("description") or ""),
                evidence=evidence,
                param_renames={str(k): str(v) for k, v in param_renames.items()},
                verified=bool(evidence),
                confidence=1.0 if evidence else 0.7,
            )
        )

    return {
        "library": lib,
        "old_version": old_v,
        "new_version": new_v,
        "changes": [c.model_dump() for c in changes],
        "format": "yaml",
        "summary": f"Parsed {len(changes)} structured YAML change(s) for {lib}.",
    }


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
    Parse YAML changelog first (canonical no-LLM path).
    If input is free-text/Markdown without an LLM, extract rules and label them unverified.
    """
    yaml_parsed = parse_yaml_changelog(text, library, old_version, new_version)
    if yaml_parsed is not None:
        return yaml_parsed

    lib, old_v, new_v = _detect_library_and_versions(text, library, old_version, new_version)
    changes: List[ChangelogChange] = []
    seen_keys = set()

    lines = text.splitlines()
    for idx, raw_line in enumerate(lines):
        line = raw_line.strip()
        if not line:
            continue

        evidence_lines = [lines[i].strip() for i in range(max(0, idx), min(len(lines), idx + 3)) if lines[i].strip()]
        evidence = " ".join(evidence_lines)

        arrow_match = re.search(
            r"`?([A-Za-z_][A-Za-z0-9_\.]*)`?\s*(?:->|→|=>)\s*`?([A-Za-z_][A-Za-z0-9_\.]*)`?",
            line,
        )
        if arrow_match:
            old_api, new_api = arrow_match.group(1), arrow_match.group(2)
            if not re.match(r"^v?\d+\.\d+", old_api, re.IGNORECASE) and old_api != new_api:
                param_renames: Dict[str, str] = {}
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
                            description=f"[unverified free-text] {line.lstrip('-*# ').strip()}",
                            evidence=evidence,
                            param_renames=param_renames,
                            verified=False,
                            confidence=0.6,
                        )
                    )
                continue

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
                        description=f"[unverified free-text] {line.lstrip('-*# ').strip()}",
                        evidence=evidence,
                        verified=False,
                        confidence=0.6,
                    )
                )

    return {
        "library": lib,
        "old_version": old_v,
        "new_version": new_v,
        "changes": [c.model_dump() for c in changes],
        "format": "free_text_unverified",
        "summary": f"Extracted {len(changes)} unverified free-text change(s) for {lib}.",
    }


def analyse_changelog(
    text: str,
    library: Optional[str] = None,
    old_version: Optional[str] = None,
    new_version: Optional[str] = None,
    provider: Optional[BaseProvider] = None,
) -> Dict[str, Any]:
    """Parse YAML changelog deterministically, or free-text with optional LLM."""
    base = parse_changelog_deterministic(text, library, old_version, new_version)

    if base.get("format") != "yaml" and provider is not None:
        try:
            prompt = (
                "Extract breaking API changes from this changelog. "
                "ONLY include changes explicitly supported by the text. Never invent replacement names.\n\n"
                f"Changelog:\n{text[:12000]}"
            )
            schema_hint = (
                '{"library": "str", "old_version": "str|null", "new_version": "str|null", '
                '"changes": [{"old_api": "str", "new_api": "str|null", "change_type": "renamed|removed|parameter_changed|import_changed|return_type_changed", '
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
                        description=item.get("description", "") if verified else f"unverified AI suggestion: {item.get('description', '')}",
                        evidence=evidence or "unverified AI suggestion",
                        param_renames=item.get("param_renames") or {},
                        verified=verified,
                        confidence=0.85 if verified else 0.5,
                    ).model_dump()
                )
        except Exception:
            pass

    return base
