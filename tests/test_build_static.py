"""build_static：纯静态打包目录产出与相对路径审计。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tools.build_static import audit_static, build_static


def test_audit_detects_absolute_prefix(tmp_path: Path):
    static = tmp_path / "static"
    static.mkdir()
    (static / "app.js").write_text('const a = "/games/x";', encoding="utf-8")

    violations = audit_static(static)

    assert len(violations) == 1
    assert "/games/" in violations[0]


def test_audit_passes_relative_paths(tmp_path: Path):
    static = tmp_path / "static"
    (static / "css").mkdir(parents=True)
    (static / "app.js").write_text(
        'const u = new URL("games/x", ROOT_DIR).pathname; const c = "./css/theme.css";',
        encoding="utf-8",
    )

    assert audit_static(static) == []


def test_build_static_copies_static_and_games(tmp_path: Path):
    root = tmp_path / "repo"
    (root / "static").mkdir(parents=True)
    (root / "games" / "demo").mkdir(parents=True)
    (root / "static" / "arcade.html").write_text("<html></html>", encoding="utf-8")
    (root / "games" / "demo" / "index.html").write_text("<html></html>", encoding="utf-8")

    out = tmp_path / "dist"
    result = build_static(out, refresh_catalog=False, root=root)

    assert (out / "static" / "arcade.html").exists()
    assert (out / "games" / "demo" / "index.html").exists()
    assert result["static_files"] == 1
    assert result["game_files"] == 1
    assert result["violations"] == []
