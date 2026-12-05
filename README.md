# TERMINAL ARCADE · 终端街机

> 一个 CRT 复古终端风的网页游戏平台：浏览器即玩，目录即游戏库，加游戏零平台代码改动。

[![Platform](https://img.shields.io/badge/platform-FastAPI-33ff77)](https://fastapi.tiangolo.com/)
[![License](https://img.shields.io/badge/license-MIT-green)](./LICENSE)

🌐 **在线演示：** https://180lisilence.github.io/gamehub/

---

## 这是什么

`gamehub` 是一个用 **Python (FastAPI)** 写的网页游戏平台，视觉采用 **CRT 复古终端 × 街机** 风格：
扫描线、荧光等宽字体、开机自检动画、打字机标题。游戏卡片像「终端程序条目」，
筛选即「输入指令」，进游戏即 `RUN <id>`，返回即 `EXIT`。

核心理念是 **「目录即游戏库」**：平台代码与游戏本体完全解耦。后期加游戏 =
复制一个文件夹 + 写一份 `manifest.json`，平台代码零改动、自动注册、自动出现在首页/分类/搜索。

## 核心特性

- **即点即玩**：浏览器访问，无需下载安装，HTML5 小游戏秒开。
- **零代码扩展**：新增游戏只需放文件夹 + 写 manifest，平台自动扫描注册。
- **复古终端 UI**：CRT 扫描线、荧光绿/琥珀双色、开机自检与打字机动效。
- **筛选 / 搜索 / 分页**：分类、标签、关键字检索，浏览器本地分页，推荐位（`featured`）。
- **热重载**：加完游戏访问 `/reload` 即可生效，无需重启服务。
- **多形态游戏**：HTML5 网页游戏 + 本地 exe 拉起（`/launch`）。

## 技术栈

原生 HTML/CSS/JS（本地优先静态壳）· FastAPI · Jinja2 · SQLite · PyInstaller · webview

**默认分发包本地优先（local-first）**：运行期不启动常驻后端，目录、筛选、搜索、排序、推荐、收藏、
最近游玩、分数、成就、存档、状态、个人评分全部在本机完成，数据不出本机；联网仅保留更新分发一项。
游戏本体为 HTML5 单文件小游戏；EXE 类型由本机壳在游戏目录内拉起（拒绝绝对路径与目录穿越）。
FastAPI + SQLite 仅作为**可选自托管 / 开发调试**路径保留。

## 运行形态

- **本地静态壳（默认形态）**：入口 `static/arcade.html`，读构建期生成的 `catalog.json`，浏览器本地完成全部交互；
  支持 PWA 安装与离线缓存（`manifest.webmanifest`、`sw.js`）。脱离 FastAPI 也能以静态目录托管到 CDN / GitHub Pages。
- **桌面分发（去服务化壳）**：`desktop.py` 基于 webview 直接加载本地静态入口，不起后台线程、不监听端口；
  打包产物含静态目录与 `games/`，不依赖 Python 后端运行时。
- **可选自托管 / 开发调试**：`python app.py` 走 FastAPI 路由 + 服务端 SQLite，容器化部署见 [`docs/deployment.md`](docs/deployment.md)。
- **已归档（实验）**：`legacy/` 下的 PyQt6 原生窗口（`native_app.py`）与开机动画原型（`main.py`）不再随主线演进，仅保留参考。

## 快速开始

```bash
# 1. 安装依赖（Web + 测试）
pip install -r requirements.txt

# 2. 启动服务（开发模式）
python app.py

# 3. 浏览器打开
#   http://127.0.0.1:8000

# 加完新游戏后，热重载（无需重启）：
#   http://127.0.0.1:8000/reload
```

## 项目结构

```
gamehub/
├── app.py                 # FastAPI 入口：启动即扫描 games/，渲染首页
├── desktop.py             # 桌面薄套壳（webview 直接加载本地静态入口，不起后台服务）
├── legacy/                # 【归档/实验】PyQt6 窗口、开机动画原型及对应 spec，不随主线演进
├── core/
│   ├── scanner.py         # 扫描 games/，校验并解析 manifest.json
│   ├── registry.py        # 注册表：查询/筛选/排序 + SQLite 热度持久化
│   └── stats.py            # SQLite 热度存储 + 短窗去重防刷
├── templates/             # Jinja2 模板（CRT 外壳 / 首页 / 游戏运行页）
├── static/                # 主题 CSS / 图片 / JS
├── games/                 # ★ 游戏库：后期加游戏只动这里（含 _template 与 README）
├── docs/                  # 部署指南、阶段复盘
├── data/                  # SQLite 与统计（运行时生成）
├── tests/                 # pytest 用例
└── requirements.txt
```

## 如何添加一款新游戏

最快方式用脚手架自动生成目录、`index.html` 与 `manifest.json`：

```bash
python tools/new_game.py                      # 交互式
python tools/new_game.py --id brick --title "打砖块" --categories "街机,休闲"
```

也可手动：在 `games/` 下新建 `<game_id>/`，放入游戏本体 `index.html`（可带自己的 js/css）和缩略图，再写一份 `manifest.json`：

```json
{
  "id": "2048",
  "title": "2048",
  "version": "1.0.0",
  "categories": ["休闲", "解谜"],
  "tags": ["数字", "益智", "单机"],
  "rating": 4.5,
  "description": "滑动合并数字，挑战 2048。",
  "entry": "index.html",
  "thumbnail": "thumb.png",
  "featured": true
}
```

保存后访问 `/reload` → 平台自动扫描注册 → 该游戏立即出现在首页、分类、搜索、标签中，平台代码零改动。

本地优先形态使用的静态目录清单在构建期离线生成，增删游戏后重跑：

```bash
python tools/build_catalog.py   # 扫描校验 games/，刷新 static/catalog.json（含跳过原因）
```

静态前端（不依赖后端接口）入口：`static/arcade.html`。它读取 `catalog.json`，在浏览器本地完成筛选 / 搜索 / 排序 / 相似推荐 / 最高分 / 评分 / 状态 / 存档 / 成就 / 统计 / 推荐；数据只存本机 localStorage。本地逻辑由 `static/js/arcade-core.js` 提供，Node 单测：

```bash
node --test tests/js/arcade-core.test.mjs
```

### 纯静态打包与离线托管

页面、脚本、清单、样式、SW 与游戏资源全部走相对路径，可脱离 FastAPI 静态目录运行。一键打包可托管目录：

```bash
python tools/build_static.py    # 刷新 catalog.json → 复制 static/ 与 games/ 到 dist/，并审计绝对路径前缀
```

- **Web / CDN / GitHub Pages**：把 `dist/` 内容作为静态目录托管即可；入口 `dist/static/arcade.html`。SW 缓存壳与封面，二次进入断网可浏览目录与已缓存游戏。
- **桌面壳**：`desktop.py` 直接加载打包进包内的 `static/arcade.html`，不起服务、不监听端口；`games/` 随包分发。
- **更新分发（唯一联网项）**：清单样例见 `static/latest.json.example`，本机默认清单 `static/latest.json`；版本比对（`planUpdate`）、清单校验（`validateUpdateManifest`）、字节数与 SHA-256 完整性校验（`checkIntegrity`）在 `arcade-core.js`。前端「检查更新」→ 下载 → 校验 → 暂存 → 重启由 SW 加载新壳，旧版壳缓存保留用于回滚；桌面包整包替换/回滚由安装器后续承接。方向见 [`docs/next-directions-local-first-v2-2026-12-05.md`](docs/next-directions-local-first-v2-2026-12-05.md)。
- **触控与可访问性**：详情页带虚拟方向键 / 动作键（转发按键到 iframe）；封面懒加载 + 异步解码；提供跳到主内容链接、按钮 aria-label 与键盘可达焦点。

## 仓库说明

- 根目录 `index.html` 是项目介绍页（CRT 风格），同时作为 GitHub Pages 站点页面。
- `templates/index.html` 是平台运行时的首页（由 FastAPI 渲染），二者用途不同。

## 许可

示例游戏均为自制或采用开源协议素材，可自由学习、二次开发与部署。
