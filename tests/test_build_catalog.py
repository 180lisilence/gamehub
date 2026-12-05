"""build_catalog：构建期扫描校验并产出静态清单，跳过原因随清单带出。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tools.build_catalog import build_catalog, write_catalog

VALID_MANIFEST = {
    "id": "2048",
    "title": "2048",
    "categories": ["休闲", "解谜"],
    "tags": ["数字", "益智"],
    "rating": 4.5,
    "description": "滑动合并数字",
    "entry": "index.html",
}


def _make_game(folder: Path, manifest: dict) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False), encoding="utf-8"
    )
    if manifest.get("entry"):
        (folder / manifest["entry"]).write_text("<html></html>", encoding="utf-8")


def test_build_catalog_serializes_valid_games(tmp_path: Path):
    games_dir = tmp_path / "games"
    _make_game(games_dir / "2048", VALID_MANIFEST)

    catalog = build_catalog(games_dir)

    assert catalog["schema"] == "terminal-arcade-catalog/v1"
    assert catalog["count"] == 1
    assert len(catalog["games"]) == 1
    entry = catalog["games"][0]
    assert entry["id"] == "2048"
    assert entry["folder"] == "2048"
    # 运行时本地热度不进构建期清单
    assert "plays" not in entry
    assert "last_played" not in entry
    assert catalog["skipped"] == []


def test_build_catalog_records_invalid_manifest(tmp_path: Path):
    games_dir = tmp_path / "games"
    _make_game(games_dir / "2048", VALID_MANIFEST)
    bad = games_dir / "bad_id"
    bad.mkdir()
    (bad / "manifest.json").write_text(
        json.dumps({"id": "bad id!", "title": "非法 id"}, ensure_ascii=False),
        encoding="utf-8",
    )

    catalog = build_catalog(games_dir)

    assert catalog["count"] == 1
    assert len(catalog["skipped"]) == 1
    assert catalog["skipped"][0]["folder"] == "bad_id"
    assert "id" in catalog["skipped"][0]["reason"]


def test_missing_thumbnail_gets_offline_placeholder_cover(tmp_path: Path):
    games_dir = tmp_path / "games"
    static_dir = tmp_path / "static"
    _make_game(games_dir / "2048", VALID_MANIFEST)

    catalog = build_catalog(games_dir, static_dir)

    entry = catalog["games"][0]
    assert entry["cover"].startswith("img/covers/")
    cover_file = static_dir / entry["cover"]
    assert cover_file.exists()
    assert "<svg" in cover_file.read_text(encoding="utf-8")


def test_no_static_dir_skips_placeholder_cover(tmp_path: Path):
    games_dir = tmp_path / "games"
    _make_game(games_dir / "2048", VALID_MANIFEST)

    catalog = build_catalog(games_dir)

    assert "cover" not in catalog["games"][0]


def test_write_catalog_creates_parent_and_roundtrips(tmp_path: Path):
    games_dir = tmp_path / "games"
    _make_game(games_dir / "2048", VALID_MANIFEST)
    catalog = build_catalog(games_dir)

    out = tmp_path / "dist" / "catalog.json"
    write_catalog(catalog, out)

    assert out.exists()
    loaded = json.loads(out.read_text(encoding="utf-8"))
    assert loaded["count"] == 1
    assert loaded["games"][0]["id"] == "2048"
