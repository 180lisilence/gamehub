"""pytest 公共夹具：构造临时 games/ 目录与注册表。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.registry import GameRegistry


def _write_manifest(folder: Path, manifest: dict) -> None:
    (folder / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False), encoding="utf-8"
    )


@pytest.fixture()
def game_factory(tmp_path: Path, request: pytest.FixtureRequest):
    """返回一个工厂：注册给定 manifest 列表，返回 (games_dir, registry)。"""

    def _factory(manifests: list[dict]) -> tuple[Path, GameRegistry]:
        games_dir = tmp_path / "games"
        games_dir.mkdir()
        for m in manifests:
            folder = games_dir / m["id"]
            folder.mkdir()
            _write_manifest(folder, m)
            if m.get("entry"):
                (folder / m["entry"]).write_text("<html></html>", encoding="utf-8")
        registry = GameRegistry(str(games_dir), db_path=tmp_path / "data" / "stats.db")
        registry.reload()
        request.addfinalizer(registry.close)
        return games_dir, registry

    return _factory


BASE_MANIFESTS = [
    {
        "id": "2048",
        "title": "2048",
        "categories": ["休闲", "解谜"],
        "tags": ["数字", "益智"],
        "rating": 4.5,
        "description": "滑动合并数字",
        "entry": "index.html",
        "featured": True,
    },
    {
        "id": "snake",
        "title": "贪吃蛇",
        "categories": ["休闲", "街机"],
        "tags": ["经典", "反应"],
        "rating": 4.3,
        "description": "方向键控制蛇身",
        "entry": "index.html",
        "featured": True,
    },
    {
        "id": "puzzle",
        "title": "记忆翻牌",
        "categories": ["解谜"],
        "tags": ["益智", "单机"],
        "rating": 4.0,
        "description": "翻牌配对记忆游戏",
        "entry": "index.html",
        "featured": False,
    },
]
