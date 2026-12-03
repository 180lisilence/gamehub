"""
registry.py — 游戏注册表：启动时扫描，提供查询/筛选/分页/排序，并回填 SQLite 热度统计。
"""
from __future__ import annotations

from pathlib import Path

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
        stats = self._stats.load_all()
        for g in self._games:
            entry = stats.get(g.id) or {"plays": 0, "last_played": ""}
            g.plays = int(entry["plays"])
            g.last_played = str(entry["last_played"])

    def record_play(self, game_id: str, client_key: str | None = None) -> bool:
        """记录一次游玩：写库并同步到内存对象。同客户端短窗重复进入不计入。"""
        recorded = self._stats.record_play(game_id, client_key)
        g = self.get_by_id(game_id)
        if g and recorded:
            g.plays += 1
            g.last_played = str(self._stats.get(game_id)["last_played"])
        return recorded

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
        counts: dict[str, int] = {}
        for g in self._games:
            for c in g.categories:
                counts[c] = counts.get(c, 0) + 1
        return sorted(counts.keys(), key=lambda c: (-counts[c], c))

    def tags(self) -> list[str]:
        counts: dict[str, int] = {}
        for g in self._games:
            for t in g.tags:
                counts[t] = counts.get(t, 0) + 1
        return sorted(counts.keys(), key=lambda t: (-counts[t], t))

    def filter(
        self,
        category: str | None = None,
        tag: str | None = None,
        search: str | None = None,
        sort: str | None = None,
    ) -> list[Game]:
        result = self._games
        if category:
            result = [g for g in result if category in g.categories]
        if tag:
            result = [g for g in result if tag in g.tags]
        if search:
            kw = search.lower()
            result = [
                g for g in result
                if kw in g.title.lower()
                or kw in g.description.lower()
                or any(kw in t.lower() for t in g.tags)
            ]

        if sort == "popular":
            result = sorted(result, key=lambda g: (-g.plays, -g.rating, g.title))
        elif sort == "recent":
            result = sorted(
                result,
                key=lambda g: (g.last_played or "0000",),
                reverse=True,
            )
        return result
