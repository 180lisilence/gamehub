"""
scanner.py — 扫描 games/ 目录，解析并校验每个游戏的 manifest.json。

后期加游戏 = 复制文件夹 + 写 manifest.json，平台代码零改动。
校验不通过的条目会被跳过，并记录原因（folder + reason），便于排查。
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

VALID_TYPES = {"html", "exe"}
# 游戏 id 仅允许字母/数字/下划线/短横线，避免目录名穿越或生成危险 URL。
ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")


def _safe_rel_path(value: str) -> bool:
    """校验相对路径：拒绝绝对路径与 `..` 穿越片段。空值视为安全。"""
    if not value:
        return True
    if value.startswith(("/", "\\")):
        return False
    p = Path(value)
    if p.is_absolute():
        return False
    return ".." not in p.parts


@dataclass
class Game:
    id: str
    title: str
    version: str = "1.0.0"
    categories: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    rating: float = 0.0
    age_rating: str = "全年龄"
    description: str = ""
    entry: str = "index.html"
    thumbnail: str = ""
    featured: bool = False
    # 类型：html = 网页游戏（iframe 打开）；exe = 本地 Windows 程序（点按钮启动）
    type: str = "html"
    exe: str = ""             # type=exe 时填写，仅允许相对游戏文件夹的 exe 路径（绝对路径/穿越被路由拒绝）
    placeholder: bool = False # 占位演示：未附带可执行文件/资源，仅作链路展示，不允许启动
    # 运行时字段
    folder: str = ""          # 相对 games/ 的文件夹名
    has_thumbnail: bool = False
    has_exe: bool = False      # type=exe 时，exe 文件是否真实存在
    # 热度统计（来自 SQLite，运行时回填）
    plays: int = 0
    last_played: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Skipped:
    """被跳过的游戏目录及原因。"""
    folder: str
    reason: str


@dataclass
class ScanResult:
    games: list[Game] = field(default_factory=list)
    skipped: list[Skipped] = field(default_factory=list)


def _as_str_list(value: object) -> list[str] | None:
    """要求值是字符串列表；不是则返回 None。"""
    if not isinstance(value, list):
        return None
    if not all(isinstance(item, str) for item in value):
        return None
    return list(value)


def _validate(raw: object) -> tuple[dict | None, str | None]:
    """校验 manifest 内容，返回 (规范化字段 dict, 错误原因)。通过时 reason 为 None。"""
    if not isinstance(raw, dict):
        return None, "manifest 不是 JSON 对象"

    game_id = raw.get("id")
    title = raw.get("title")
    if not isinstance(game_id, str) or not game_id.strip():
        return None, "缺少或非法的 id（需非空字符串）"
    game_id = game_id.strip()
    if not ID_RE.match(game_id):
        return None, "id 仅允许字母/数字/下划线/短横线"
    if not isinstance(title, str) or not title.strip():
        return None, "缺少或非法的 title（需非空字符串）"

    g_type = raw.get("type", "html")
    if g_type not in VALID_TYPES:
        return None, f"非法 type: {g_type!r}（允许 {sorted(VALID_TYPES)}）"

    categories = _as_str_list(raw.get("categories", []))
    if categories is None:
        return None, "categories 需为字符串列表"
    tags = _as_str_list(raw.get("tags", []))
    if tags is None:
        return None, "tags 需为字符串列表"

    rating = raw.get("rating", 0)
    if not isinstance(rating, (int, float)) or isinstance(rating, bool):
        return None, "rating 需为数字"
    if not (0 <= float(rating) <= 5):
        return None, "rating 需在 0~5 之间"

    def _str(key: str, default: str) -> str:
        val = raw.get(key, default)
        return val if isinstance(val, str) else default

    entry = _str("entry", "index.html")
    thumbnail = _str("thumbnail", "")
    exe = _str("exe", "")
    for label, val in (("entry", entry), ("thumbnail", thumbnail), ("exe", exe)):
        if not _safe_rel_path(val):
            return None, f"{label} 为非法相对路径（禁止绝对路径或 `..` 穿越）"

    fields = {
        "id": game_id,
        "title": title.strip(),
        "version": _str("version", "1.0.0"),
        "categories": categories,
        "tags": tags,
        "rating": float(rating),
        "age_rating": _str("age_rating", "全年龄"),
        "description": _str("description", ""),
        "entry": entry,
        "thumbnail": thumbnail,
        "featured": bool(raw.get("featured", False)),
        "type": g_type,
        "exe": exe,
        "placeholder": bool(raw.get("placeholder", False)),
    }
    return fields, None


def scan_with_skipped(games_dir: str | Path) -> ScanResult:
    """扫描目录，返回成功加载的游戏与被跳过条目（含原因）。"""
    games_path = Path(games_dir)
    result = ScanResult()
    if not games_path.exists():
        return result

    seen_ids: set[str] = set()
    for child in sorted(games_path.iterdir()):
        if not child.is_dir():
            continue
        # 忽略模板/隐藏目录（_template、.xxx），不计入跳过项
        if child.name.startswith(("_", ".")):
            continue
        manifest_file = child / "manifest.json"
        if not manifest_file.exists():
            result.skipped.append(Skipped(child.name, "缺少 manifest.json"))
            continue

        try:
            raw = json.loads(manifest_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            result.skipped.append(Skipped(child.name, f"JSON 解析失败: {e}"))
            continue

        fields, reason = _validate(raw)
        if reason is not None:
            result.skipped.append(Skipped(child.name, reason))
            continue
        if fields["id"] in seen_ids:
            result.skipped.append(Skipped(child.name, f"重复游戏 id: {fields['id']}"))
            continue
        seen_ids.add(fields["id"])

        thumb = fields["thumbnail"]
        has_thumb = bool(thumb) and (child / thumb).exists()

        exe_rel = fields["exe"]
        has_exe = False
        if fields["type"] == "exe" and exe_rel:
            exe_candidate = Path(exe_rel)
            if not exe_candidate.is_absolute():
                exe_candidate = child / exe_rel
            has_exe = exe_candidate.exists()

        result.games.append(Game(
            folder=child.name,
            has_thumbnail=has_thumb,
            has_exe=has_exe,
            **fields,
        ))

    return result


def scan_games(games_dir: str | Path) -> list[Game]:
    """兼容旧接口：只返回成功加载的游戏列表。"""
    return scan_with_skipped(games_dir).games
