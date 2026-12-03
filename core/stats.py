"""
stats.py — SQLite 持久化：游戏点击计数、最近游玩时间。

设计：
- 数据库文件默认放在 games/ 同级的 data/ 目录（可注入任意路径，便于测试用临时库）。
- 以游戏 id 为主键，记录 plays（累计点击/进入次数）与 last_played（ISO 时间字符串）。
- 表结构缺失时自动建表；损坏/不存在的记录按默认值处理，不影响其他游戏。
"""
from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS stats (
    id           TEXT PRIMARY KEY,
    plays        INTEGER NOT NULL DEFAULT 0,
    last_played  TEXT NOT NULL DEFAULT ''
);
"""


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


class StatsStore:
    """游戏热度统计的 SQLite 封装。"""

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    def load_all(self) -> dict[str, dict[str, object]]:
        """返回 {game_id: {"plays": int, "last_played": str}}。"""
        rows = self._conn.execute("SELECT id, plays, last_played FROM stats").fetchall()
        return {
            row["id"]: {"plays": int(row["plays"]), "last_played": row["last_played"]}
            for row in rows
        }

    def record_play(self, game_id: str) -> None:
        """记录一次游玩：plays +1，刷新 last_played。"""
        now = _now_iso()
        self._conn.execute(
            """
            INSERT INTO stats (id, plays, last_played)
            VALUES (?, 1, ?)
            ON CONFLICT(id) DO UPDATE SET
                plays = plays + 1,
                last_played = excluded.last_played
            """,
            (game_id, now),
        )
        self._conn.commit()

    def get(self, game_id: str) -> dict[str, object]:
        row = self._conn.execute(
            "SELECT plays, last_played FROM stats WHERE id = ?", (game_id,)
        ).fetchone()
        if row is None:
            return {"plays": 0, "last_played": ""}
        return {"plays": int(row["plays"]), "last_played": row["last_played"]}

    def close(self) -> None:
        self._conn.close()
