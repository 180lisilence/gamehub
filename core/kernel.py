"""
kernel.py — 本地优先纯内核：筛选 / 搜索 / 排序 / 标签聚合 / 相似推荐 / 分页。

本模块**不依赖** FastAPI、SQLite 或任何运行时框架，只在 `Game` 数据列表上做纯计算；
同一套逻辑可被现有 FastAPI 注册表、静态前端清单（catalog.json）和本地桌面壳复用。
运行期热度（plays / last_played）属于本机数据，由调用方回填，内核不负责读取或持久化。
"""
from __future__ import annotations

from .scanner import Game

# 构建期目录清单序列化时剔除的运行时本地字段（不写进 catalog.json）。
_RUNTIME_FIELDS = ("plays", "last_played")

# 排序方式白名单；未识别值视为默认（按原始顺序）。
_SORT_KEYS = {"popular", "recent"}

# 每页默认条数；后端路由、JS 前端分页共用这一单一来源。
PER_PAGE = 12


def _matches_search(game: Game, keyword: str) -> bool:
    kw = keyword.lower()
    if kw in game.title.lower():
        return True
    if kw in game.description.lower():
        return True
    return any(kw in t.lower() for t in game.tags)


def filter_games(
    games: list[Game],
    category: str | None = None,
    tag: str | None = None,
    search: str | None = None,
    sort: str | None = None,
) -> list[Game]:
    """按分类 / 标签 / 关键字过滤，再按指定方式排序；返回新列表，不改原顺序语义。"""
    result = games
    if category:
        result = [g for g in result if category in g.categories]
    if tag:
        result = [g for g in result if tag in g.tags]
    if search:
        result = [g for g in result if _matches_search(g, search)]

    if sort == "popular":
        result = sorted(result, key=lambda g: (-g.plays, -g.rating, g.title))
    elif sort == "recent":
        result = sorted(result, key=lambda g: (g.last_played or "0000",), reverse=True)
    return list(result)


def collect_categories(games: list[Game]) -> list[str]:
    """聚合全部分类，按出现次数降序、同次数按名称升序。"""
    counts: dict[str, int] = {}
    for g in games:
        for c in g.categories:
            counts[c] = counts.get(c, 0) + 1
    return sorted(counts.keys(), key=lambda c: (-counts[c], c))


def collect_tags(games: list[Game]) -> list[str]:
    """聚合全部标签，按出现次数降序、同次数按名称升序。"""
    counts: dict[str, int] = {}
    for g in games:
        for t in g.tags:
            counts[t] = counts.get(t, 0) + 1
    return sorted(counts.keys(), key=lambda t: (-counts[t], t))


def _similarity_score(target: Game, other: Game) -> int:
    """重合度：分类重合权重 2，标签重合权重 1。"""
    shared_categories = len(set(target.categories) & set(other.categories))
    shared_tags = len(set(target.tags) & set(other.tags))
    return shared_categories * 2 + shared_tags


def similar_games(target: Game, games: list[Game], limit: int = 6) -> list[Game]:
    """按标签 / 分类重合度推荐相似游戏；排除自身与占位演示。

    同分时按评分降序、标题升序兜底。热度加权由调用方在本机数据上另行叠加。
    """
    candidates = [
        g for g in games
        if g.id != target.id and not g.placeholder
    ]
    scored = [(_similarity_score(target, g), g) for g in candidates]
    scored = [(score, g) for score, g in scored if score > 0]
    scored.sort(key=lambda item: (-item[0], -item[1].rating, item[1].title))
    return [g for _, g in scored[:limit]]


def paginate(
    items: list[Game], page: int, per_page: int = PER_PAGE
) -> tuple[list[Game], int, int, int]:
    """分页切片。

    返回 `(page_items, total, total_pages, page)`；越界页码被收敛到合法区间。
    """
    total = len(items)
    total_pages = max(1, (total + per_page - 1) // per_page) if total else 1
    page = max(1, min(page, total_pages))
    start = (page - 1) * per_page
    return items[start:start + per_page], total, total_pages, page


def game_to_catalog_dict(game: Game) -> dict:
    """把一款游戏序列化成构建期目录条目；剔除运行时本地热度字段。"""
    data = game.to_dict()
    for field in _RUNTIME_FIELDS:
        data.pop(field, None)
    return data
