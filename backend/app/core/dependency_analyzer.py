"""Static import & call-site dependency graph builder."""

from typing import Any, Dict, List, Set


def build_dependency_graph(
    imports_map: Dict[str, List[str]],
    detected_calls: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Build a static module dependency graph from Python imports and detected deprecated calls.
    Note: Represents static import relationships, not complete runtime dynamic dispatch.
    """
    affected_files: Set[str] = {c["file_path"] for c in detected_calls}
    all_files = sorted(imports_map.keys())

    # Map module stem -> file_path for internal edges
    module_lookup: Dict[str, str] = {}
    for fp in all_files:
        stem = fp.rsplit(".", 1)[0]
        mod = stem.replace("/", ".")
        module_lookup[mod] = fp
        module_lookup[stem] = fp
        module_lookup[f"./{stem}"] = fp
        module_lookup[f"@/{stem.removeprefix('src/')}"] = fp
        module_lookup[stem.rsplit("/", 1)[-1]] = fp

    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, str]] = []
    downstream_affected: Set[str] = set()

    for fp in all_files:
        imports = imports_map.get(fp, [])
        for imp in imports:
            imp_tail = imp.lstrip("./").rsplit("/", 1)[-1]
            target_file = (
                module_lookup.get(imp)
                or module_lookup.get(imp_tail)
                or module_lookup.get(imp.split(".")[0])
            )
            if target_file and target_file != fp:
                edges.append({"source": fp, "target": target_file, "label": "imports"})
                if target_file in affected_files:
                    downstream_affected.add(fp)

    calls_per_file: Dict[str, int] = {}
    for c in detected_calls:
        calls_per_file[c["file_path"]] = calls_per_file.get(c["file_path"], 0) + 1

    for fp in all_files:
        is_affected = fp in affected_files
        is_downstream = fp in downstream_affected
        nodes.append(
            {
                "id": fp,
                "label": fp,
                "affected": is_affected,
                "downstream": is_downstream and not is_affected,
                "deprecated_count": calls_per_file.get(fp, 0),
                "import_count": len(imports_map.get(fp, [])),
            }
        )

    total_files = len(all_files)
    affected_count = len(affected_files)
    total_calls = len(detected_calls)

    if total_calls == 0:
        impact_rating = "LOW"
    elif affected_count >= 5 or total_calls >= 10 or len(downstream_affected) >= 3:
        impact_rating = "CRITICAL"
    elif affected_count >= 3 or total_calls >= 5:
        impact_rating = "HIGH"
    elif total_calls >= 2:
        impact_rating = "MEDIUM"
    else:
        impact_rating = "LOW"

    high_impact_modules = sorted(
        [fp for fp, cnt in calls_per_file.items() if cnt > 0],
        key=lambda f: calls_per_file[f],
        reverse=True,
    )

    return {
        "total_files_analysed": total_files,
        "total_affected_files": affected_count,
        "downstream_affected_files": sorted(downstream_affected),
        "deprecated_calls_count": total_calls,
        "high_impact_modules": high_impact_modules,
        "impact_rating": impact_rating,
        "nodes": nodes,
        "edges": edges,
        "note": "Derived from static Python AST imports; dynamic runtime imports are not evaluated.",
    }
