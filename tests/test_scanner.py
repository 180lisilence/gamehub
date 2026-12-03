"""scanner：manifest 解析、缺字段/损坏跳过、运行时字段回填。"""
from __future__ import annotations

import json
from pathlib import Path

from core.scanner import scan_games


def _make(dir_path: Path, name: str, raw: dict | str) -> None:
    folder = dir_path / name
    folder.mkdir()
    manifest = folder / "manifest.json"
    if isinstance(raw, str):
        manifest.write_text(raw, encoding="utf-8")
    else:
        manifest.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")


def test_scan_parses_valid_games(tmp_path: Path):
    _make(tmp_path, "a", {"id": "a", "title": "游戏A"})
    _make(tmp_path, "b", {"id": "b", "title": "游戏B", "categories": ["街机"]})
    games = scan_games(tmp_path)
    assert {g.id for g in games} == {"a", "b"}
    b = next(g for g in games if g.id == "b")
    assert b.categories == ["街机"]
    assert b.folder == "b"
    assert b.type == "html"


def test_skip_missing_manifest(tmp_path: Path):
    (tmp_path / "empty").mkdir()
    _make(tmp_path, "ok", {"id": "ok", "title": "OK"})
    games = scan_games(tmp_path)
    assert [g.id for g in games] == ["ok"]


def test_skip_broken_json(tmp_path: Path):
    _make(tmp_path, "broken", "{not json")
    _make(tmp_path, "ok", {"id": "ok", "title": "OK"})
    games = scan_games(tmp_path)
    assert [g.id for g in games] == ["ok"]


def test_skip_missing_id_or_title(tmp_path: Path):
    _make(tmp_path, "no_title", {"id": "x"})
    _make(tmp_path, "no_id", {"title": "y"})
    _make(tmp_path, "ok", {"id": "ok", "title": "OK"})
    games = scan_games(tmp_path)
    assert [g.id for g in games] == ["ok"]


def test_thumbnail_and_exe_flags(tmp_path: Path):
    folder = tmp_path / "demo"
    folder.mkdir()
    (folder / "thumb.png").write_bytes(b"x")
    (folder / "app.exe").write_bytes(b"x")
    (folder / "manifest.json").write_text(json.dumps({
        "id": "demo", "title": "Demo", "type": "exe",
        "exe": "app.exe", "thumbnail": "thumb.png",
    }), encoding="utf-8")
    games = scan_games(tmp_path)
    g = games[0]
    assert g.has_thumbnail is True
    assert g.has_exe is True
