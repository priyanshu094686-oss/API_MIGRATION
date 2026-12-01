"""Tests for multi-language scanning and patching (TypeScript, JavaScript, Go, Java)."""

from pathlib import Path

from app.core.ast_analyzer import scan_repository
from app.core.dependency_analyzer import build_dependency_graph
from app.core.migration_planner import generate_migration_plan
from app.core.patch_generator import generate_patches_for_workspace
from app.models.schemas import ChangelogChange


def test_typescript_and_javascript_scan_and_patch(tmp_path: Path):
    ts_file = tmp_path / "src" / "ffmpeg-manager.ts"
    ts_file.parent.mkdir(parents=True, exist_ok=True)
    ts_file.write_text(
        'import { FFmpeg } from "@ffmpeg/ffmpeg";\n'
        "export async function initVideo(ffmpeg: FFmpeg) {\n"
        "  await ffmpeg.load({ coreURL: 'a', wasmURL: 'b' });\n"
        "  await ffmpeg.deleteFile('tmp.mp4');\n"
        "}\n",
        encoding="utf-8",
    )

    js_file = tmp_path / "src" / "legacy.js"
    js_file.write_text(
        "import { initVideo } from './ffmpeg-manager';\n"
        "export function run() { return initVideo(null); }\n",
        encoding="utf-8",
    )

    changes = [
        ChangelogChange(
            old_api="ffmpeg.load",
            new_api="ffmpeg.initialize",
            change_type="renamed",
            evidence="ffmpeg.load -> ffmpeg.initialize",
        ),
        ChangelogChange(
            old_api="ffmpeg.deleteFile",
            new_api="ffmpeg.unlink",
            change_type="renamed",
            evidence="ffmpeg.deleteFile -> ffmpeg.unlink",
        ),
    ]

    scan_res = scan_repository(tmp_path, changes)
    assert scan_res["files_analysed"] == 2
    assert scan_res["languages_detected"] == {"typescript": 1, "javascript": 1}
    assert len(scan_res["detected_calls"]) == 2
    assert scan_res["detected_calls"][0]["containing_function"] == "initVideo"

    dep_graph = build_dependency_graph(scan_res["imports_map"], scan_res["detected_calls"])
    assert dep_graph["total_affected_files"] == 1
    assert "src/legacy.js" in dep_graph["downstream_affected_files"]

    plan = generate_migration_plan(scan_res["detected_calls"], dep_graph)
    patches = generate_patches_for_workspace(tmp_path, plan["plan_items"], changes)
    assert len(patches) == 1
    assert "ffmpeg.initialize" in patches[0].modified_code
    assert "ffmpeg.unlink" in patches[0].modified_code
    assert "-  await ffmpeg.load(" in patches[0].unified_diff
    assert "+  await ffmpeg.initialize(" in patches[0].unified_diff


def test_go_and_java_scanning(tmp_path: Path):
    (tmp_path / "main.go").write_text(
        'package main\nimport "fmt"\nfunc main() {\n\tfmt.Println("hi")\n}\n',
        encoding="utf-8",
    )
    (tmp_path / "App.java").write_text(
        "import java.util.List;\npublic class App {\n  public void run() { LegacyApi.callOld(); }\n}\n",
        encoding="utf-8",
    )
    changes = [
        ChangelogChange(old_api="fmt.Println", new_api="fmt.Print", evidence="Println -> Print"),
        ChangelogChange(old_api="LegacyApi.callOld", new_api="NewApi.callNew", evidence="callOld -> callNew"),
    ]
    scan_res = scan_repository(tmp_path, changes)
    assert scan_res["files_analysed"] == 2
    assert scan_res["languages_detected"] == {"go": 1, "java": 1}
    assert len(scan_res["detected_calls"]) == 2
