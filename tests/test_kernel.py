"""kernel：纯内核筛选 / 搜索 / 排序 / 聚合 / 相似推荐 / 分页 / 清单序列化。"""
from __future__ import annotations

from conftest import BASE_MANIFESTS

from core import kernel


def _games(registry):
    return registry.all


def test_filter_by_category_tag_search(game_factory):
    _, registry = game_factory(BASE_MANIFESTS)
    games = _games(registry)

    assert [g.id for g in kernel.filter_games(games, category="解谜")] == ["2048", "puzzle"]
    assert {g.id for g in kernel.filter_games(games, tag="益智")} == {"2048", "puzzle"}
    assert [g.id for g in kernel.filter_games(games, search="蛇")] == ["snake"]
    assert [g.id for g in kernel.filter_games(games, category="休闲", tag="反应")] == ["snake"]


def test_collect_categories_and_tags_ordered_by_count(game_factory):
    _, registry = game_factory(BASE_MANIFESTS)
    games = _games(registry)

    categories = kernel.collect_categories(games)
    # 「休闲」「解谜」各出现 2 次，「街机」1 次
    assert categories.index("休闲") < categories.index("街机")
    assert categories.index("解谜") < categories.index("街机")

    tags = kernel.collect_tags(games)
    assert "益智" in tags and "经典" in tags


def test_popular_sort_uses_plays_then_rating(game_factory):
    _, registry = game_factory(BASE_MANIFESTS)
    registry.record_play("snake")
    registry.record_play("snake")
    registry.record_play("2048")

    popular = kernel.filter_games(registry.all, sort="popular")
    assert popular[0].id == "snake"
    assert popular[1].id == "2048"


def test_similar_games_share_tags_and_categories(game_factory):
    _, registry = game_factory(BASE_MANIFESTS)
    target = registry.get_by_id("2048")

    similar = kernel.similar_games(target, registry.all, limit=2)
    # 2048 与记忆翻牌共享分类「解谜」+ 标签「益智」，重合度最高
    assert similar[0].id == "puzzle"
    # 自身不会出现在推荐里
    assert target.id not in [g.id for g in similar]


def test_paginate_clamps_page_and_slices():
    games = [type("G", (), {"id": str(i)}) for i in range(25)]  # 轻量占位对象
    items, total, total_pages, page = kernel.paginate(games, page=99, per_page=12)
    assert total == 25
    assert total_pages == 3
    assert page == 3
    assert len(items) == 1


def test_catalog_dict_strips_runtime_fields(game_factory):
    _, registry = game_factory(BASE_MANIFESTS)
    registry.record_play("2048")
    game = registry.get_by_id("2048")

    data = kernel.game_to_catalog_dict(game)
    assert data["id"] == "2048"
    assert "plays" not in data
    assert "last_played" not in data
    assert data["title"] == "2048"
