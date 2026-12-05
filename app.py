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
import sqlite3
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import quote, urlparse

import jinja2
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from core import kernel
from core.registry import GameRegistry

# 平台展示名与每页条数（单一来源，避免多处内联字面量）。
PLATFORM_NAME = "TERMINAL ARCADE"
PER_PAGE = kernel.PER_PAGE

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
# 可选管理令牌：设置后 /reload 等管理接口需携带 X-Admin-Token 或 ?token=；未设置则不启用鉴权。
ADMIN_TOKEN = os.getenv("ARCADE_ADMIN_TOKEN", "")


@asynccontextmanager
async def lifespan(app: FastAPI):
    registry.reload()
    yield
    registry.close()


app = FastAPI(title=PLATFORM_NAME, lifespan=lifespan)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    """统一安全响应头：基础 CSP，限制内嵌脚本/样式来源。"""
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; "
        "font-src 'self'; "
        "connect-src 'self'; "
        "frame-src 'self'; "
        "base-uri 'self'; "
        "frame-ancestors 'self'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = (
        "camera=(), microphone=(), geolocation=(), gyroscope=(), interest-cohort=()"
    )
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


def _query_params(
    category: str | None, tag: str | None, q: str | None, sort: str | None
) -> str:
    """把当前筛选上下文拼成查询串，供分页/标签链接复用（参数做百分号编码）。"""
    parts = []
    if category:
        parts.append(f"category={quote(category)}")
    if tag:
        parts.append(f"tag={quote(tag)}")
    if q:
        parts.append(f"q={quote(q)}")
    if sort:
        parts.append(f"sort={quote(sort)}")
    return ("&" + "&".join(parts)) if parts else ""


def _is_admin(request: Request) -> bool:
    """未配置管理令牌时视为放行；配置后校验请求头或查询串令牌。"""
    if not ADMIN_TOKEN:
        return True
    return (
        request.headers.get("x-admin-token", "") == ADMIN_TOKEN
        or request.query_params.get("token", "") == ADMIN_TOKEN
    )


def _origin_of(addr: str) -> str | None:
    """从绝对 URL 提取 scheme://host:port；非法或缺项返回 None。"""
    try:
        parsed = urlparse(addr)
        if not parsed.scheme or not parsed.netloc:
            return None
        return f"{parsed.scheme}://{parsed.netloc}"
    except ValueError:
        return None


def _same_origin(request: Request) -> bool:
    """同源校验：有 Origin/Referer 时比对来源站点；无来源头（本机 curl/直连）放行。"""
    target = f"{request.url.scheme}://{request.url.netloc}"
    origin = request.headers.get("origin")
    if origin:
        return _origin_of(origin) == target
    referer = request.headers.get("referer")
    if referer:
        return _origin_of(referer) == target
    return True


def _authorize_admin(request: Request) -> None:
    """管理类接口鉴权 + 跨站校验：令牌不符 401，跨站来源 403。"""
    if not _is_admin(request):
        raise HTTPException(status_code=401, detail="未授权：管理令牌无效")
    if not _same_origin(request):
        raise HTTPException(status_code=403, detail="跨站请求已拒绝")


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

    page_items, total, total_pages, page = kernel.paginate(filtered, page, PER_PAGE)

    query = _query_params(category, tag, q, sort)

    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "platform_name": PLATFORM_NAME,
            "per_page": PER_PAGE,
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
    except sqlite3.Error:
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
    # 反代部署时优先取 X-Forwarded-For 首个地址，避免所有访问被记成同一个代理 IP。
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        client_key = forwarded.split(",")[0].strip()
    else:
        client_key = request.client.host if request.client else None
    registry.record_play(game_id, client_key)
    return templates.TemplateResponse(
        request,
        "game.html",
        {
            "game": game,
            "game_url": f"/games/{game.folder}/{game.entry}",
            "platform_name": PLATFORM_NAME,
            "desktop_mode": DESKTOP_MODE,
        },
    )


@app.get("/reload")
def reload_games(request: Request):
    """热重载：加完游戏访问这个地址即可，不用重启。配置 ARCADE_ADMIN_TOKEN 后需鉴权。"""
    _authorize_admin(request)
    registry.reload()
    return {"status": "ok", "loaded": len(registry.all)}


@app.get("/launch/{game_id}")
def launch(request: Request, game_id: str):
    """启动本地 exe 游戏。仅桌面模式 + type=exe 可用；Web 环境拒绝拉起。"""
    _authorize_admin(request)
    import subprocess
    game = registry.get_by_id(game_id)
    if not game:
        raise HTTPException(status_code=404, detail="游戏不存在")
    if not DESKTOP_MODE:
        raise HTTPException(status_code=400, detail="当前为 Web 环境，不支持拉起本地 EXE 程序")
    if game.type != "exe":
        raise HTTPException(status_code=400, detail="该游戏不是 exe 类型")
    if game.placeholder:
        raise HTTPException(status_code=400, detail="占位演示：未附带可执行文件，不可启动")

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
    except OSError:
        # 不把底层 OSError 文本（可能含本机路径）回显给请求方
        raise HTTPException(status_code=500, detail="启动失败：本机程序无法运行")


if __name__ == "__main__":
    import uvicorn

    host = os.getenv("ARCADE_HOST", "127.0.0.1")
    port = int(os.getenv("ARCADE_PORT", "8000"))
    uvicorn.run(app, host=host, port=port)
