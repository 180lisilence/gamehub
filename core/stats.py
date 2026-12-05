"""
stats.py — SQLite 持久化：游戏点击计数、最近游玩时间。

设计：
- 数据库文件默认放在 games/ 同级的 data/ 目录（可注入任意路径，便于测试用临时库）。
- 以游戏 id 为主键，记录 plays（累计点击/进入次数）与 last_played（ISO 时间字符串）。
- 内存层按 (游戏 id, 客户端标识) 做短时间窗去重，防止同一客户端反复刷新刷高热度；
  过期键定期清理，避免长驻服务内存无限增长。
- 连接开启 WAL 与 busy_timeout，降低并发写锁冲突；写库失败回滚并返回 False，不向上抛 500。
- 表结构缺失时自动建表；损坏/不存在的记录按默认值处理，不影响其他游戏。
"""
from __future__ import annotations

import sqlite3
import time
from datetime import datetime, timedelta
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS stats (
    id           TEXT PRIMARY KEY,
    plays        INTEGER NOT NULL DEFAULT 0,
    last_played  TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_stats_plays ON stats(plays DESC);
CREATE INDEX IF NOT EXISTS idx_stats_last ON stats(last_played DESC);

-- 日粒度聚合：为「最近热门 / 趋势」展示打底
CREATE TABLE IF NOT EXISTS stats_daily (
    id    TEXT NOT NULL,
    day   TEXT NOT NULL,
    plays INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (id, day)
);
CREATE INDEX IF NOT EXISTS idx_stats_daily_day ON stats_daily(day);
"""

DEFAULT_DEDUPE_SECONDS = 30
DEFAULT_RETENTION_DAYS = 180
# 去重内存缓存上限：超过后淘汰最旧的一批，防止极端情况下字典无限膨胀。
_RECENT_MAX = 10_000


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


class StatsStore:
    """游戏热度统计的 SQLite 封装，带短窗去重。"""

    def __init__(self, db_path: str | Path, dedupe_seconds: int = DEFAULT_DEDUPE_SECONDS):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.dedupe_seconds = dedupe_seconds
        self._recent: dict[tuple[str, str], float] = {}
        self._conn: sqlite3.Connection | None = None
        self._closed = False
        self._connect()

    def _connect(self) -> None:
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        # 并发写：WAL 减少读写互斥，busy_timeout 让锁等待而非立刻失败
        self._conn.execute("PRAGMA busy_timeout=5000")
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.executescript(SCHEMA)
        self._conn.commit()
        self._closed = False

    def _ensure(self) -> sqlite3.Connection:
        """连接被关闭后按需重连，支持进程内重复生命周期（如测试场景）。"""
        if self._closed or self._conn is None:
            self._connect()
        return self._conn

    def _prune_recent(self, now: float) -> None:
        """清逝去重窗口内已过期的键；缓存超上限时淘汰最旧的一批。"""
        expired = [k for k, ts in self._recent.items() if now - ts >= self.dedupe_seconds]
        for k in expired:
            del self._recent[k]
        if len(self._recent) > _RECENT_MAX:
            ordered = sorted(self._recent.items(), key=lambda kv: kv[1])
            for k, _ in ordered[: len(self._recent) // 5]:
                del self._recent[k]

    def load_all(self) -> dict[str, dict[str, object]]:
        """返回 {game_id: {"plays": int, "last_played": str}}。"""
        conn = self._ensure()
        rows = conn.execute("SELECT id, plays, last_played FROM stats").fetchall()
        return {
            row["id"]: {"plays": int(row["plays"]), "last_played": row["last_played"]}
            for row in rows
        }

    def record_play(
        self,
        game_id: str,
        client_key: str | None = None,
        dedupe_seconds: int | None = None,
    ) -> bool:
        """记录一次游玩。同一客户端在去重窗口内重复进入不计入。

        返回 True 表示本次计入热度；False 表示被去重跳过，或写库失败。
        """
        window = self.dedupe_seconds if dedupe_seconds is None else dedupe_seconds
        now = time.time()
        if client_key:
            recent_key = (game_id, client_key)
            last = self._recent.get(recent_key)
            if last is not None and now - last < window:
                return False
            self._recent[recent_key] = now
            self._prune_recent(now)

        conn = self._ensure()
        try:
            conn.execute(
                """
                INSERT INTO stats (id, plays, last_played)
                VALUES (?, 1, ?)
                ON CONFLICT(id) DO UPDATE SET
                    plays = plays + 1,
                    last_played = excluded.last_played
                """,
                (game_id, _now_iso()),
            )
            conn.execute(
                """
                INSERT INTO stats_daily (id, day, plays)
                VALUES (?, ?, 1)
                ON CONFLICT(id, day) DO UPDATE SET plays = plays + 1
                """,
                (game_id, _today()),
            )
            conn.commit()
        except sqlite3.Error:
            conn.rollback()
            return False
        return True

    def daily(self, game_id: str) -> dict[str, int]:
        """返回 {day: 当日游玩次数}，用于趋势展示。"""
        conn = self._ensure()
        rows = conn.execute(
            "SELECT day, plays FROM stats_daily WHERE id = ? ORDER BY day",
            (game_id,),
        ).fetchall()
        return {row["day"]: int(row["plays"]) for row in rows}

    def totals_by_day(self) -> dict[str, int]:
        """返回 {day: 全平台当日总游玩次数}。"""
        conn = self._ensure()
        rows = conn.execute(
            "SELECT day, SUM(plays) AS total FROM stats_daily GROUP BY day ORDER BY day"
        ).fetchall()
        return {row["day"]: int(row["total"]) for row in rows}

    def prune_daily(self, keep_days: int = DEFAULT_RETENTION_DAYS) -> int:
        """清理超过保留期的日聚合记录，返回删除行数。"""
        conn = self._ensure()
        cutoff = (datetime.now() - timedelta(days=keep_days)).strftime("%Y-%m-%d")
        cur = conn.execute("DELETE FROM stats_daily WHERE day < ?", (cutoff,))
        conn.commit()
        return cur.rowcount

    def get(self, game_id: str) -> dict[str, object]:
        conn = self._ensure()
        row = conn.execute(
            "SELECT plays, last_played FROM stats WHERE id = ?", (game_id,)
        ).fetchone()
        if row is None:
            return {"plays": 0, "last_played": ""}
        return {"plays": int(row["plays"]), "last_played": row["last_played"]}

    def close(self) -> None:
        if self._conn is not None:
            try:
                self._conn.close()
            except sqlite3.Error:
                pass
        self._closed = True
