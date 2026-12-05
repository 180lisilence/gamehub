"""scanner：manifest 解析、缺字段/损坏跳过、运行时字段回填。"""
from __future__ import annotations

import json
from pathlib import Path

from core.scanner import scan_games, scan_with_skipped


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


def test_skipped_records_reasons(tmp_path: Path):
    (tmp_path / "no_manifest").mkdir()  # 空目录，无 manifest.json
    _make(tmp_path, "broken", "{bad json")
    _make(tmp_path, "no_title", {"id": "x"})
    _make(tmp_path, "bad_type", {"id": "b", "title": "B", "type": "flash"})
    _make(tmp_path, "bad_cats", {"id": "c", "title": "C", "categories": "休闲"})
    _make(tmp_path, "ok", {"id": "ok", "title": "OK"})

    result = scan_with_skipped(tmp_path)
    assert [g.id for g in result.games] == ["ok"]
    reasons = {s.folder: s.reason for s in result.skipped}
    assert "缺少 manifest.json" in reasons["no_manifest"]
    assert "JSON 解析失败" in reasons["broken"]
    assert "title" in reasons["no_title"]
    assert "type" in reasons["bad_type"]
    assert "categories" in reasons["bad_cats"]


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


def test_duplicate_id_skipped(tmp_path: Path):
    _make(tmp_path, "one", {"id": "dup", "title": "A"})
    _make(tmp_path, "two", {"id": "dup", "title": "B"})
    result = scan_with_skipped(tmp_path)
    assert [g.id for g in result.games] == ["dup"]
    assert any("重复游戏 id" in s.reason for s in result.skipped)


def test_traversal_paths_rejected(tmp_path: Path):
    bad = {
        "id": "traversal",
        "title": "T",
        "entry": "../evil.html",
        "thumbnail": "../../x.png",
        "exe": "..\\escape.exe",
    }
    _make(tmp_path, "traversal", bad)
    result = scan_with_skipped(tmp_path)
    assert result.games == []
    assert any("路径" in s.reason for s in result.skipped)


def test_absolute_path_rejected(tmp_path: Path):
    _make(tmp_path, "abs", {"id": "abs", "title": "A", "entry": "/etc/evil.html"})
    result = scan_with_skipped(tmp_path)
    assert result.games == []


def test_rating_out_of_range_rejected(tmp_path: Path):
    _make(tmp_path, "high", {"id": "high", "title": "H", "rating": 9.9})
    _make(tmp_path, "low", {"id": "low", "title": "L", "rating": -1})
    result = scan_with_skipped(tmp_path)
    assert result.games == []
    assert len(result.skipped) == 2


def test_invalid_id_charset_rejected(tmp_path: Path):
    _make(tmp_path, "bad", {"id": "bad id/../", "title": "X"})
    result = scan_with_skipped(tmp_path)
    assert result.games == []
    assert any("id" in s.reason for s in result.skipped)


def test_placeholder_flag_parsed(tmp_path: Path):
    _make(tmp_path, "demo", {"id": "demo", "title": "Demo", "placeholder": True})
    games = scan_games(tmp_path)
    assert games[0].placeholder is True
