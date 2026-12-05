"""
build_static.py — 产出可独立托管的纯静态目录 `dist/`。

本地优先打包：把 `static/`（壳、脚本、清单、SW、清单默认 latest.json）与
`games/`（游戏本体与封面）复制到 `dist/`，保持相对路径布局，可直接托管到
CDN / GitHub Pages / 静态文件服务器，或作为桌面包的资源目录。

打包前审计静态源码，确认没有写死 `/static/`、`/games/` 绝对前缀（子路径部署
或 file:// 下会失效）。只做本地文件复制与文本扫描，不联网、不写数据库。

用法：
    python tools/build_static.py
    python tools/build_static.py --out dist --no-refresh
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tools.build_catalog import (
    DEFAULT_GAMES,
    DEFAULT_STATIC,
    build_catalog,
    write_catalog,
)

# 引号/括号后跟的绝对资源前缀；相对路径（./、../、URL 推导）不匹配。
ABS_PREFIX_RE = re.compile(r"""["'(]/(?:static|games)/""")
TEXT_SUFFIXES = {".html", ".js", ".css", ".json", ".webmanifest"}


def audit_static(static_dir: Path) -> list[str]:
    """扫描静态源码中的绝对资源前缀，返回违规行清单（空 = 全部相对路径）。"""
    violations: list[str] = []
    if not static_dir.exists():
        return violations
    for path in sorted(static_dir.rglob("*")):
        if path.suffix not in TEXT_SUFFIXES:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for lineno, line in enumerate(text.splitlines(), 1):
            if ABS_PREFIX_RE.search(line):
                violations.append(f"{path.relative_to(static_dir)}:{lineno}: {line.strip()}")
    return violations


def _copy_tree(src: Path, dst: Path) -> int:
    if not src.exists():
        return 0
    shutil.copytree(src, dst, dirs_exist_ok=True)
    return sum(1 for p in dst.rglob("*") if p.is_file())


def build_static(out_dir: Path, refresh_catalog: bool = True, root: Path = ROOT) -> dict:
    """构建静态目录；返回输出路径、文件数与路径审计违规清单。"""
    if refresh_catalog:
        catalog = build_catalog(DEFAULT_GAMES, DEFAULT_STATIC)
        write_catalog(catalog, DEFAULT_STATIC / "catalog.json")

    violations = audit_static(root / "static")

    if out_dir.exists():
        shutil.rmtree(out_dir)
    static_count = _copy_tree(root / "static", out_dir / "static")
    games_count = _copy_tree(root / "games", out_dir / "games")

    return {
        "out": out_dir,
        "static_files": static_count,
        "game_files": games_count,
        "violations": violations,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="打包纯静态可托管目录 dist/")
    parser.add_argument("--out", default=str(ROOT / "dist"), help="输出目录")
    parser.add_argument("--no-refresh", action="store_true", help="不重建 catalog.json，直接打包现有清单")
    args = parser.parse_args()

    result = build_static(Path(args.out), refresh_catalog=not args.no_refresh)
    print(f"[ok] 静态包写入 {result['out']}：静态 {result['static_files']} 个文件，"
          f"游戏 {result['game_files']} 个文件")
    if result["violations"]:
        print("[warn] 发现绝对资源前缀，子路径部署可能失效：")
        for v in result["violations"]:
            print(f"  - {v}")
        return 1
    print("[ok] 路径审计通过：资源全部为相对路径")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
