"""stats：持久化计数与短窗去重防刷。"""
from __future__ import annotations

import sqlite3
import time

from conftest import BASE_MANIFESTS

from core.stats import StatsStore


def test_record_play_persists(tmp_path):
    store = StatsStore(tmp_path / "s.db")
    try:
        store.record_play("g1", client_key="ip-a")
        store.record_play("g1", client_key="ip-b")
        assert store.get("g1")["plays"] == 2
    finally:
        store.close()


def test_dedupe_same_client_within_window(tmp_path):
    store = StatsStore(tmp_path / "s.db", dedupe_seconds=30)
    try:
        assert store.record_play("g1", client_key="ip-a") is True
        # 同客户端窗口内重复进入不计入
        assert store.record_play("g1", client_key="ip-a") is False
        assert store.get("g1")["plays"] == 1
    finally:
        store.close()


def test_dedupe_expires_after_window(tmp_path):
    store = StatsStore(tmp_path / "s.db", dedupe_seconds=1)
    try:
        store.record_play("g1", client_key="ip-a")
        time.sleep(1.1)
        assert store.record_play("g1", client_key="ip-a") is True
        assert store.get("g1")["plays"] == 2
    finally:
        store.close()


def test_daily_aggregate(tmp_path):
    store = StatsStore(tmp_path / "s.db")
    try:
        store.record_play("g1", client_key="a")
        store.record_play("g1", client_key="b")
        daily = store.daily("g1")
        assert sum(daily.values()) == 2
        assert sum(store.totals_by_day().values()) == 2
    finally:
        store.close()


def test_registry_record_play_dedupes(game_factory):
    _, registry = game_factory(BASE_MANIFESTS)
    registry.record_play("2048", client_key="ip-x")
    recorded = registry.record_play("2048", client_key="ip-x")
    assert recorded is False
    assert registry.get_by_id("2048").plays == 1


def test_write_failure_returns_false(monkeypatch, tmp_path):
    store = StatsStore(tmp_path / "s.db")

    class _BoomConn:
        def execute(self, *_args, **_kwargs):
            raise sqlite3.Error("database is locked")

        def commit(self):
            pass

        def rollback(self):
            pass

    monkeypatch.setattr(store, "_ensure", lambda: _BoomConn())
    try:
        assert store.record_play("g1") is False
    finally:
        store.close()


def test_prune_daily_removes_old_rows(tmp_path):
    store = StatsStore(tmp_path / "s.db")
    try:
        store.record_play("g1")
        store._conn.execute(
            "INSERT INTO stats_daily (id, day, plays) VALUES (?, '2000-01-01', 5)",
            ("g1",),
        )
        store._conn.commit()
        removed = store.prune_daily(keep_days=180)
        assert removed >= 1
        assert "2000-01-01" not in store.daily("g1")
    finally:
        store.close()
