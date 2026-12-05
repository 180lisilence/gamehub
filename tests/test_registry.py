"""registry：筛选、标签/分类/搜索、排序、热度回填与写库。"""
from __future__ import annotations

from conftest import BASE_MANIFESTS


def test_loads_all_games(game_factory):
    _, registry = game_factory(BASE_MANIFESTS)
    assert len(registry.all) == 3
    assert {g.id for g in registry.featured} == {"2048", "snake"}


def test_filter_by_category(game_factory):
    _, registry = game_factory(BASE_MANIFESTS)
    res = registry.filter(category="解谜")
    assert [g.id for g in res] == ["2048", "puzzle"]


def test_filter_by_tag(game_factory):
    _, registry = game_factory(BASE_MANIFESTS)
    res = registry.filter(tag="益智")
    assert {g.id for g in res} == {"2048", "puzzle"}


def test_filter_by_search(game_factory):
    _, registry = game_factory(BASE_MANIFESTS)
    res = registry.filter(search="蛇")
    assert [g.id for g in res] == ["snake"]


def test_filter_search_matches_tag(game_factory):
    _, registry = game_factory(BASE_MANIFESTS)
    # 标签「数字」挂在 2048 上，按标签关键字应能搜到
    res = registry.filter(search="数字")
    assert [g.id for g in res] == ["2048"]


def test_filter_combines_constraints(game_factory):
    _, registry = game_factory(BASE_MANIFESTS)
    res = registry.filter(category="休闲", tag="反应")
    assert [g.id for g in res] == ["snake"]


def test_categories_and_tags_aggregated(game_factory):
    _, registry = game_factory(BASE_MANIFESTS)
    assert "休闲" in registry.categories()
    assert "经典" in registry.tags()


def test_record_play_persists_and_sorts_popular(game_factory):
    _, registry = game_factory(BASE_MANIFESTS)
    registry.record_play("snake")
    registry.record_play("snake")
    registry.record_play("2048")

    snake = registry.get_by_id("snake")
    assert snake.plays == 2
    assert snake.last_played

    # 重新从库回填，计数应保留
    registry.reload()
    assert registry.get_by_id("snake").plays == 2
    assert registry.get_by_id("2048").plays == 1

    popular = registry.filter(sort="popular")
    assert popular[0].id == "snake"
    assert popular[1].id == "2048"


def test_recent_sort_orders_by_last_played(game_factory):
    import time
    _, registry = game_factory(BASE_MANIFESTS)
    registry.record_play("2048")
    time.sleep(1.1)  # 保证两条 last_played 时间戳不同
    registry.record_play("puzzle")
    recent = registry.filter(sort="recent")
    assert recent[0].id == "puzzle"


def test_get_by_id_missing_returns_none(game_factory):
    _, registry = game_factory(BASE_MANIFESTS)
    assert registry.get_by_id("nope") is None


def test_record_play_unknown_id_writes_no_orphan(game_factory):
    _, registry = game_factory(BASE_MANIFESTS)
    recorded = registry.record_play("does_not_exist", client_key="ip-z")
    assert recorded is False
    # 未知 id 不应在 stats 表留下孤儿记录
    assert "does_not_exist" not in registry._stats.load_all()
