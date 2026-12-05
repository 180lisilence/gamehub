"""
desktop.py — TERMINAL ARCADE 桌面版启动器（本地优先，不起后台服务）。

直接加载打包进本地的静态产物 `static/arcade.html`，不再启动 uvicorn 线程、
不监听本地端口。HTML5 游戏在壳内 webview 直接运行；EXE 类型游戏由本机壳拉起，
路径只允许落在游戏目录内，拒绝绝对路径与目录穿越。
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import webview

# 游戏目录名白名单：仅字母/数字/下划线/短横线，拒绝目录段穿越与隐藏/特殊目录。
_FOLDER_RE = re.compile(r"^[A-Za-z0-9_-]+$")

# 打包后：静态资源在 _MEIPASS 临时目录；开发时相对脚本目录。
if getattr(sys, "frozen", False):
    BUNDLE_DIR = Path(sys._MEIPASS)  # type: ignore[attr-defined]
    EXE_DIR = Path(sys.executable).parent
else:
    BUNDLE_DIR = Path(__file__).resolve().parent
    EXE_DIR = BUNDLE_DIR

ENTRY_HTML = BUNDLE_DIR / "static" / "arcade.html"
GAMES_DIR = BUNDLE_DIR / "games"

# 桌面窗口展示常量（标题 / 尺寸 / 背景色），集中在此便于统一调整。
PLATFORM_NAME = "TERMINAL ARCADE"
WINDOW_TITLE = f"{PLATFORM_NAME} — 终端街机"
WINDOW_WIDTH = 1100
WINDOW_HEIGHT = 800
WINDOW_BG = "#000000"


def _resolve_exe(game_folder: str, exe_rel: str) -> Path | None:
    """解析游戏 EXE 路径：目录名先过白名单，再仅允许游戏目录内的相对路径，拒绝穿越/越界绝对路径。"""
    if not exe_rel or not game_folder or not _FOLDER_RE.match(game_folder):
        return None
    raw = Path(exe_rel)
    if raw.is_absolute():
        return None
    base = (GAMES_DIR / game_folder).resolve()
    candidate = (base / raw).resolve()
    if not candidate.is_relative_to(base):
        return None
    return candidate if candidate.exists() else None


class DesktopApi:
    """暴露给 webview 前端的本机能力（仅 EXE 类型游戏使用）。"""

    def launch_exe(self, game_folder: str, exe_rel: str) -> dict:
        exe_path = _resolve_exe(game_folder, exe_rel)
        if exe_path is None:
            return {"status": "error", "detail": "EXE 路径非法或不存在"}
        try:
            subprocess.Popen([str(exe_path)], cwd=str(exe_path.parent))
            return {"status": "ok", "launched": exe_path.name}
        except OSError as e:
            return {"status": "error", "detail": f"启动失败: {e}"}


def main() -> None:
    if not ENTRY_HTML.exists():
        raise SystemExit(f"找不到本地静态入口: {ENTRY_HTML}")

    api = DesktopApi()
    webview.create_window(
        WINDOW_TITLE,
        url=ENTRY_HTML.as_uri(),
        width=WINDOW_WIDTH,
        height=WINDOW_HEIGHT,
        resizable=True,
        background_color=WINDOW_BG,
        js_api=api,
    )
    # 本机能力经 JS 桥暴露为 window.pywebview.api；前端按需调用。
    webview.start()


if __name__ == "__main__":
    main()
