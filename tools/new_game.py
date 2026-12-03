"""
new_game.py — 交互式脚手架：在 games/ 下生成一款新游戏的目录与 manifest。

用法：
    python tools/new_game.py                      # 交互式填写
    python tools/new_game.py --id brick --title "打砖块" \
        --categories "街机,休闲" --tags "反应,单机" --description "接球反弹消砖"

生成后：把游戏本体写入 index.html，缩略图命名 thumb.png，访问 /reload 即自动注册。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GAMES_DIR = ROOT / "games"

INDEX_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>{title}</title>
<style>
  body {{ background:#000; color:#33ff33; font-family:monospace;
         display:flex; flex-direction:column; align-items:center; padding:20px; margin:0; }}
</style>
</head>
<body>
  <h1>{title}</h1>
  <p>在这里实现游戏本体。</p>
</body>
</html>
"""


def _split_csv(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def _ask(prompt: str, default: str = "") -> str:
    raw = input(f"{prompt}{f' [{default}]' if default else ''}: ").strip()
    return raw or default


def main() -> int:
    parser = argparse.ArgumentParser(description="生成新游戏目录与 manifest")
    parser.add_argument("--id", help="游戏 id（英文/数字，目录名）")
    parser.add_argument("--title", help="游戏标题")
    parser.add_argument("--categories", help="分类，逗号分隔")
    parser.add_argument("--tags", help="标签，逗号分隔")
    parser.add_argument("--description", default="", help="玩法一句话介绍")
    args = parser.parse_args()

    game_id = args.id or _ask("游戏 id（英文/数字）")
    title = args.title or _ask("游戏标题")
    categories = _split_csv(args.categories or _ask("分类（逗号分隔）", "休闲"))
    tags = _split_csv(args.tags or _ask("标签（逗号分隔）", "单机"))
    description = args.description or _ask("玩法介绍")

    if not game_id or not title:
        print("[错误] id 与标题不能为空。")
        return 1

    target = GAMES_DIR / game_id
    if target.exists():
        print(f"[错误] 目录已存在：{target}")
        return 1

    target.mkdir(parents=True)
    (target / "index.html").write_text(
        INDEX_HTML.format(title=title), encoding="utf-8"
    )

    manifest = {
        "id": game_id,
        "title": title,
        "version": "1.0.0",
        "categories": categories,
        "tags": tags,
        "rating": 4.0,
        "age_rating": "全年龄",
        "description": description,
        "entry": "index.html",
        "thumbnail": "thumb.png",
        "featured": False,
    }
    (target / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(f"[ok] 已生成 {target}")
    print("下一步：写入游戏本体 index.html、放入缩略图 thumb.png，然后访问 /reload。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
