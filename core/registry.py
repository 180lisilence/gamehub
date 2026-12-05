"""
registry.py — 游戏注册表：启动时扫描，提供查询/筛选/分页/排序，并回填 SQLite 热度统计。
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from . import kernel
from .scanner import Game, Skipped, scan_with_skipped
from .stats import StatsStore


class GameRegistry:
    def __init__(self, games_dir: str, db_path: str | Path | None = None):
        self.games_dir = Path(games_dir)
        self._games: list[Game] = []
        self._skipped: list[Skipped] = []
        # 默认数据库放在 games/ 同级 data/ 目录；测试可注入临时 db_path
        if db_path is None:
            db_path = self.games_dir.parent / "data" / "stats.db"
        self._stats = StatsStore(db_path)

    def reload(self) -> None:
        """重新扫描 games/ 目录，回填热度统计，并记录被跳过的条目。"""
        scan = scan_with_skipped(str(self.games_dir))
        self._games = scan.games
        self._skipped = scan.skipped
        try:
            self._stats.prune_daily()
        except sqlite3.Error:
            pass
        stats = self._stats.load_all()
        for g in self._games:
            entry = stats.get(g.id) or {"plays": 0, "last_played": ""}
            g.plays = int(entry["plays"])
            g.last_played = str(entry["last_played"])

    def record_play(self, game_id: str, client_key: str | None = None) -> bool:
        """记录一次游玩：写库并同步到内存对象。同客户端短窗重复进入不计入。

        未知游戏 id 不写库，避免在 stats 表留下孤儿记录。
        """
        g = self.get_by_id(game_id)
        if g is None:
            return False
        recorded = self._stats.record_play(game_id, client_key)
        if recorded:
            g.plays += 1
            g.last_played = str(self._stats.get(game_id)["last_played"])
        return recorded

    def close(self) -> None:
        """关闭底层统计数据库连接。"""
        self._stats.close()

    @property
    def all(self) -> list[Game]:
        return self._games

    @property
    def skipped(self) -> list[Skipped]:
        """校验未通过、被跳过的游戏目录及原因。"""
        return self._skipped

    def get_by_id(self, game_id: str) -> Game | None:
        for g in self._games:
            if g.id == game_id:
                return g
        return None

    @property
    def featured(self) -> list[Game]:
        return [g for g in self._games if g.featured]

    def categories(self) -> list[str]:
        """所有出现过的分类，按出现次数排序。"""
        return kernel.collect_categories(self._games)

    def tags(self) -> list[str]:
        return kernel.collect_tags(self._games)

    def filter(
        self,
        category: str | None = None,
        tag: str | None = None,
        search: str | None = None,
        sort: str | None = None,
    ) -> list[Game]:
        return kernel.filter_games(
            self._games, category=category, tag=tag, search=search, sort=sort
        )

    def similar_to(self, game_id: str, limit: int = 6) -> list[Game]:
        """基于标签 / 分类重合度推荐相似游戏；目标不存在时返回空列表。"""
        target = self.get_by_id(game_id)
        if target is None:
            return []
        return kernel.similar_games(target, self._games, limit=limit)
