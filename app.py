"""
TERMINAL ARCADE — 终端街机
FastAPI 入口：启动即扫描 games/，渲染首页。

运行：
    cd gamehub
    pip install -r requirements.txt
    python app.py
然后浏览器打开 http://127.0.0.1:8000
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import jinja2
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from core.registry import GameRegistry

# ---- 路径处理：兼容 PyInstaller 打包 ----
# 打包后：templates/static 在 _MEIPASS 临时目录；games/ 在 exe 旁边（外部，方便加游戏）
# 开发时：全部相对脚本目录
if getattr(sys, "frozen", False):
    BUNDLE_DIR = Path(sys._MEIPASS)          # PyInstaller 解压目录（内含 templates/static）
    EXE_DIR = Path(sys.executable).parent     # exe 所在目录（games/ 放这里）
else:
    BUNDLE_DIR = Path(__file__).parent
    EXE_DIR = Path(__file__).parent

TEMPLATES_DIR = BUNDLE_DIR / "templates"
STATIC_DIR = BUNDLE_DIR / "static"
GAMES_DIR = EXE_DIR / "games"

# 运行环境：ARCADE_DESKTOP=1 表示本地桌面模式，可拉起 EXE；默认 Web 模式禁用 EXE。
DESKTOP_MODE = os.getenv("ARCADE_DESKTOP", "0") == "1"

app = FastAPI(title="TERMINAL ARCADE")


@app.middleware("http")
async def security_headers(request: Request, call_next):
    """统一安全响应头：基础 CSP，限制内嵌脚本/样式来源。"""
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; "
        "frame-src 'self'; "
        "base-uri 'self'; "
        "frame-ancestors 'self'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


# 静态文件
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# 游戏本体静态挂载
app.mount("/games", StaticFiles(directory=GAMES_DIR), name="games")

# Jinja2 模板（关闭缓存，兼容 Python 3.14）
_jinja_env = jinja2.Environment(
    loader=jinja2.FileSystemLoader(str(TEMPLATES_DIR)),
    cache_size=0,
    auto_reload=True,
)
templates = Jinja2Templates(env=_jinja_env)

# 启动时扫描游戏库
registry = GameRegistry(str(GAMES_DIR))
registry.reload()


@app.on_event("startup")
def startup():
    registry.reload()
    print(f"[startup] 已加载 {len(registry.all)} 款游戏")
    for g in registry.all:
        print(f"  - [{g.id}] {g.title}  (分类: {', '.join(g.categories) or '无'})")


def _query_params(
    category: str | None, tag: str | None, q: str | None, sort: str | None
) -> str:
    """把当前筛选上下文拼成查询串，供分页/标签链接复用。"""
    parts = []
    if category:
        parts.append(f"category={category}")
    if tag:
        parts.append(f"tag={tag}")
    if q:
        parts.append(f"q={q}")
    if sort:
        parts.append(f"sort={sort}")
    return ("&" + "&".join(parts)) if parts else ""


@app.get("/", response_class=HTMLResponse)
def index(
    request: Request,
    category: str | None = None,
    tag: str | None = None,
    q: str | None = None,
    sort: str | None = None,
    page: int = 1,
):
    filtered = registry.filter(category=category, tag=tag, search=q, sort=sort)
    featured = registry.featured

    # 分页（每页 12 款）
    per_page = 12
    total = len(filtered)
    total_pages = max(1, (total + per_page - 1) // per_page)
    page = max(1, min(page, total_pages))
    start = (page - 1) * per_page
    page_items = filtered[start:start + per_page]

    query = _query_params(category, tag, q, sort)

    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "platform_name": "TERMINAL ARCADE",
            "games": page_items,
            "featured_games": featured,
            "categories": registry.categories(),
            "tags": registry.tags(),
            "current_category": category,
            "current_tag": tag,
            "current_q": q,
            "current_sort": sort,
            "query": query,
            "page": page,
            "total_pages": total_pages,
            "total": total,
        },
    )


@app.get("/healthz")
def healthz():
    """健康检查：返回服务与数据库状态，供监控/部署探活。"""
    db_ok = True
    try:
        registry._stats.get("__health__")
    except OSError:
        db_ok = False
    return {"status": "ok" if db_ok else "degraded", "games": len(registry.all), "db": db_ok}


@app.get("/api/games/skipped")
def skipped_games():
    """列出校验未通过、被跳过的游戏目录及原因。"""
    return {
        "skipped": [{"folder": s.folder, "reason": s.reason} for s in registry.skipped],
    }


@app.get("/play/{game_id}", response_class=HTMLResponse)
def play(request: Request, game_id: str):
    game = registry.get_by_id(game_id)
    if not game:
        raise HTTPException(status_code=404, detail="游戏不存在")
    client_key = request.client.host if request.client else None
    registry.record_play(game_id, client_key)
    return templates.TemplateResponse(
        request,
        "game.html",
        {
            "game": game,
            "game_url": f"/games/{game.folder}/{game.entry}",
            "platform_name": "TERMINAL ARCADE",
            "desktop_mode": DESKTOP_MODE,
        },
    )


@app.get("/reload")
def reload_games():
    """热重载：加完游戏访问这个地址即可，不用重启。"""
    registry.reload()
    return {"status": "ok", "loaded": len(registry.all)}


@app.get("/launch/{game_id}")
def launch(game_id: str):
    """启动本地 exe 游戏。仅桌面模式 + type=exe 可用；Web 环境拒绝拉起。"""
    import subprocess
    game = registry.get_by_id(game_id)
    if not game:
        raise HTTPException(status_code=404, detail="游戏不存在")
    if not DESKTOP_MODE:
        raise HTTPException(status_code=400, detail="当前为 Web 环境，不支持拉起本地 EXE 程序")
    if game.type != "exe":
        raise HTTPException(status_code=400, detail="该游戏不是 exe 类型")

    # 解析 exe 路径：只允许游戏文件夹内的相对路径，拒绝目录穿越/越界绝对路径
    base_dir = (GAMES_DIR / game.folder).resolve()
    raw_path = Path(game.exe)
    if raw_path.is_absolute():
        raise HTTPException(status_code=400, detail="EXE 路径不允许使用绝对路径")
    exe_path = (base_dir / raw_path).resolve()
    if not exe_path.is_relative_to(base_dir):
        raise HTTPException(status_code=400, detail="EXE 路径越界，已拦截")
    if not exe_path.exists():
        raise HTTPException(status_code=404, detail=f"找不到 exe 文件: {exe_path.name}")

    work_dir = str(exe_path.parent)
    try:
        # 用游戏所在目录当工作目录，保证它能找到同目录的 DLL/资源
        subprocess.Popen([str(exe_path)], cwd=work_dir)
        return {"status": "ok", "launched": exe_path.name}
    except OSError as e:
        raise HTTPException(status_code=500, detail=f"启动失败: {e}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
