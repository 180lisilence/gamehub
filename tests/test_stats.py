"""stats：持久化计数与短窗去重防刷。"""
from __future__ import annotations

import time

from conftest import BASE_MANIFESTS

from core.stats import StatsStore


def test_record_play_persists(tmp_path):
    store = StatsStore(tmp_path / "s.db")
    store.record_play("g1", client_key="ip-a")
    store.record_play("g1", client_key="ip-b")
    assert store.get("g1")["plays"] == 2


def test_dedupe_same_client_within_window(tmp_path):
    store = StatsStore(tmp_path / "s.db", dedupe_seconds=30)
    assert store.record_play("g1", client_key="ip-a") is True
    # 同客户端窗口内重复进入不计入
    assert store.record_play("g1", client_key="ip-a") is False
    assert store.get("g1")["plays"] == 1


def test_dedupe_expires_after_window(tmp_path):
    store = StatsStore(tmp_path / "s.db", dedupe_seconds=1)
    store.record_play("g1", client_key="ip-a")
    time.sleep(1.1)
    assert store.record_play("g1", client_key="ip-a") is True
    assert store.get("g1")["plays"] == 2


def test_daily_aggregate(tmp_path):
    store = StatsStore(tmp_path / "s.db")
    store.record_play("g1", client_key="a")
    store.record_play("g1", client_key="b")
    daily = store.daily("g1")
    assert sum(daily.values()) == 2
    assert sum(store.totals_by_day().values()) == 2


def test_registry_record_play_dedupes(game_factory):
    _, registry = game_factory(BASE_MANIFESTS)
    registry.record_play("2048", client_key="ip-x")
    recorded = registry.record_play("2048", client_key="ip-x")
    assert recorded is False
    assert registry.get_by_id("2048").plays == 1
