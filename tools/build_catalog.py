"""
build_catalog.py — 构建期扫描校验 games/，产出静态目录清单 `catalog.json`。

本地优先改造的第一步：清单在发版前离线生成，运行期前端 / 桌面壳直接读取，
不再请求期扫描目录或依赖后端进程。校验规则沿用 `core/scanner.py`
（id 字符集、路径穿越、评分范围、重复 id 等），被跳过的目录连同原因一并写入清单。

用法：
    python tools/build_catalog.py
    python tools/build_catalog.py --games games --out static/catalog.json

只做只读扫描与 JSON 写出，不写数据库、不联网。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import kernel
from core.scanner import scan_with_skipped

CATALOG_SCHEMA = "terminal-arcade-catalog/v1"
DEFAULT_GAMES = ROOT / "games"
DEFAULT_STATIC = ROOT / "static"
DEFAULT_OUT = ROOT / "static" / "catalog.json"


def _xml_escape(value: str) -> str:
    """转义 SVG 文本中的 XML 特殊字符。"""
    return (
        str(value)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def ensure_placeholder_cover(game, static_dir: str | Path | None) -> str | None:
    """缺封面时离线生成一张 CRT 风格占位 SVG，返回相对 static/ 的路径；无静态目录则跳过。"""
    if static_dir is None:
        return None
    covers = Path(static_dir) / "img" / "covers"
    covers.mkdir(parents=True, exist_ok=True)
    initial = _xml_escape((game.title or game.id)[:1].upper())
    title = _xml_escape(game.title or game.id)
    game_id = _xml_escape(game.id)
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="320" height="200" viewBox="0 0 320 200">'
        '<rect width="320" height="200" fill="#0a0e0a"/>'
        '<rect x="1" y="1" width="318" height="198" fill="none" stroke="#33ff33" stroke-opacity="0.4"/>'
        f'<text x="160" y="92" font-family="monospace" font-size="56" fill="#33ff33" text-anchor="middle">{initial}</text>'
        f'<text x="160" y="140" font-family="monospace" font-size="16" fill="#5a9a5a" text-anchor="middle">{title}</text>'
        f'<text x="160" y="164" font-family="monospace" font-size="11" fill="#3a6a3a" text-anchor="middle">{game_id}</text>'
        "</svg>"
    )
    path = covers / f"{game.id}.svg"
    path.write_text(svg, encoding="utf-8")
    return f"img/covers/{game.id}.svg"


def build_catalog(games_dir: str | Path, static_dir: str | Path | None = None) -> dict:
    """扫描游戏目录，组装可序列化的目录清单 dict（不含运行时本地热度字段）。

    缺封面条目在 `static_dir` 下离线生成占位 SVG，并在条目里写 `cover` 相对路径；
    传 `static_dir=None`（如测试）时不落盘占位图。
    """
    scan = scan_with_skipped(games_dir)
    games = []
    for g in scan.games:
        entry = kernel.game_to_catalog_dict(g)
        if not g.has_thumbnail:
            cover = ensure_placeholder_cover(g, static_dir)
            if cover:
                entry["cover"] = cover
        games.append(entry)
    return {
        "schema": CATALOG_SCHEMA,
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "count": len(games),
        "games": games,
        "skipped": [{"folder": s.folder, "reason": s.reason} for s in scan.skipped],
    }


def write_catalog(catalog: dict, out_path: str | Path) -> Path:
    """把清单写入 JSON 文件；父目录不存在时创建。返回最终路径。"""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(catalog, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="构建静态游戏目录清单 catalog.json")
    parser.add_argument("--games", default=str(DEFAULT_GAMES), help="游戏目录")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="清单输出路径")
    args = parser.parse_args()

    catalog = build_catalog(args.games, DEFAULT_STATIC)
    out = write_catalog(catalog, args.out)
    print(f"[ok] 写入 {out}：{catalog['count']} 款游戏，"
          f"{len(catalog['skipped'])} 条跳过")
    for skipped in catalog["skipped"]:
        print(f"  [skip] {skipped['folder']}: {skipped['reason']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
