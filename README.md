# TERMINAL ARCADE · 终端街机

> 一个 CRT 复古终端风的本地优先（local-first）网页游戏平台：浏览器即玩，目录即游戏库，加游戏零平台代码改动；运行期不依赖常驻后端，数据不出本机。

[![Platform](https://img.shields.io/badge/platform-FastAPI-33ff77)](https://fastapi.tiangolo.com/)
[![License](https://img.shields.io/badge/license-MIT-green)](./LICENSE)

🌐 **在线演示：** https://180lisilence.github.io/gamehub/

---

## 这是什么

`gamehub` 是一个 **CRT 复古终端 × 街机** 风格的游戏平台：扫描线、荧光等宽字体、开机自检动画、打字机标题。游戏卡片像「终端程序条目」，筛选即「输入指令」，进游戏即 `RUN <id>`，返回即 `EXIT`。

核心理念是 **「目录即游戏库」**：平台代码与游戏本体完全解耦。后期加游戏 = 复制一个文件夹 + 写一份 `manifest.json`，平台代码零改动、自动注册、自动出现在首页 / 分类 / 搜索。

**本地优先定位**：默认分发包运行期不启动常驻后端，目录、筛选、搜索、排序、推荐、收藏、最近游玩、最高分、成就、存档、状态、个人评分全部在本机完成；联网只保留更新分发一项。FastAPI + SQLite 仅作为可选自托管 / 开发调试路径保留。

## 核心特性

- **即点即玩**：浏览器访问，无需下载安装，HTML5 小游戏秒开。
- **零代码扩展**：新增游戏只需放文件夹 + 写 manifest，构建期脚本扫描注册。
- **复古终端 UI**：CRT 扫描线、荧光绿 / 琥珀双色、开机自检与打字机动效；高对比与扫描线可开关。
- **本地个人维度**：收藏、最近游玩、本机最高分、个人评分、游戏状态（待玩 / 在玩 / 通关 / 弃坑）、成就、存档、本机统计与画像推荐，全部落本机存储。
- **PWA 离线**：manifest + Service Worker 预缓存应用壳，二次进入断网可浏览目录与已缓存游戏，可安装到桌面 / 手机。
- **更新通道**：版本清单 → 下载 → 字节数 + SHA-256 完整性校验 → IndexedDB 暂存；旧版缓存保留用于回滚。
- **多形态分发**：静态 PWA / CDN / GitHub Pages、webview 桌面壳、可选 FastAPI 自托管。
- **安全隔离**：iframe postMessage 白名单与来源校验；EXE 类型仅桌面本机拉起，拒绝绝对路径与目录穿越；占位演示禁止启动。

## 技术栈

原生 HTML / CSS / JS（本地优先静态壳）· FastAPI · Jinja2 · SQLite · PyInstaller · pywebview

- **纯内核**：Python 侧 `core/kernel.py`（过滤 / 搜索 / 排序 / 聚合 / 相似 / 分页，不依赖框架）；浏览器 / Node 共用 `static/js/arcade-core.js`。
- **游戏本体**：HTML5 单文件小游戏；EXE 类型由本机壳在游戏目录内拉起。
- **数据**：本机 localStorage（小体量偏好 / 收藏 / 评分 / 状态）+ IndexedDB（更新暂存；最高分 / 成就 / 存档后续迁移方向见方向展望）。

## 运行形态

| 形态 | 入口 | 说明 |
| --- | --- | --- |
| 本地静态壳（默认） | `static/arcade.html` | 读构建期生成的 `catalog.json`，浏览器本地完成全部交互；支持 PWA 安装与离线缓存，可静态托管到 CDN / GitHub Pages。 |
| 桌面分发（去服务化壳） | `desktop.py` | 基于 webview 直接加载本地静态入口，不起后台线程、不监听端口；打包产物含静态目录与 `games/`，不依赖 Python 后端运行时。 |
| 可选自托管 / 开发调试 | `python app.py` | FastAPI 路由 + 服务端 SQLite；容器化部署见 [`docs/deployment.md`](docs/deployment.md)。 |
| 已归档（实验） | `legacy/` | PyQt6 原生窗口与开机动画原型，不再随主线演进，仅保留参考。 |

## 快速开始

### 开发调试（FastAPI）

```bash
# 1. 安装依赖（Web + 测试）
pip install -r requirements.txt

# 2. 启动服务
python app.py

# 3. 浏览器打开
#    http://127.0.0.1:8000

# 加完新游戏后，热重载（无需重启）：
#    http://127.0.0.1:8000/reload
```

### 纯静态形态

```bash
# 构建期扫描校验 games/，刷新 static/catalog.json
python tools/build_catalog.py

# 前端入口：static/arcade.html（脱离后端，本地读清单渲染）
```

### 桌面壳

```bash
pip install -r requirements-desktop.txt
python desktop.py
```

## 项目结构

```
gamehub/
├── app.py                 # FastAPI 入口：启动即扫描 games/，渲染首页（可选自托管路径）
├── desktop.py             # 桌面薄套壳（webview 直接加载本地静态入口，不起后台服务）
├── legacy/                # 【归档/实验】PyQt6 窗口、开机动画原型及对应 spec
├── core/
│   ├── kernel.py          # 纯内核：过滤/搜索/排序/聚合/相似/分页，不依赖 FastAPI/SQLite
│   ├── scanner.py         # 扫描 games/，校验并解析 manifest.json
│   ├── registry.py        # 注册表：查询/筛选/排序 + SQLite 热度持久化（委托内核）
│   └── stats.py           # SQLite 热度存储 + 短窗去重防刷
├── templates/             # Jinja2 模板（CRT 外壳 / 首页 / 游戏运行页）
├── static/
│   ├── arcade.html        # 静态前端入口（本地优先形态）
│   ├── js/arcade-core.js  # JS 纯内核 + 本地存储适配器 + 更新决策/校验
│   ├── js/arcade-app.js   # 静态前端应用：渲染/交互/面板/更新/存档闭环
│   ├── css/theme-crt.css  # CRT 主题
│   ├── catalog.json        # 构建期生成的静态目录清单
│   ├── sw.js              # Service Worker 离线缓存
│   ├── manifest.webmanifest
│   └── offline.html
├── games/                 # ★ 游戏库：后期加游戏只动这里（含 _template 与 README）
├── tools/                  # 脚手架、清单构建、静态打包、封面生成
├── tests/                  # pytest 用例 + Node 纯内核单测
├── docs/                   # 部署指南、开发记录、方向展望、AI 对话总结、阶段复盘
├── data/                  # SQLite 与统计（运行时生成，已 gitignore）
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

- 自托管形态：保存后访问 `/reload` → 平台自动扫描注册 → 该游戏立即出现在首页、分类、搜索、标签中。
- 本地优先形态：重跑 `python tools/build_catalog.py` 刷新静态清单；字段说明与错误码见 [`games/README.md`](games/README.md)。

## 测试与质量基线

```bash
# Python 静态检查
python -m ruff check .

# pytest + 覆盖率（门槛 80%）
python -m pytest -q --cov=core --cov=app --cov-report=term --cov-fail-under=80

# JS 纯内核单测（Node）
node --test tests/js/arcade-core.test.mjs

# 静态打包 + 相对路径审计
python tools/build_static.py
```

当前基线：ruff 全过；pytest **63 passed**，总覆盖率 **93.83%**；Node **20 passed / 0 fail**；打包路径审计通过。GitHub Actions CI 接入 ruff + pytest + Node 测试 + 静态打包审计。

## 纯静态打包与离线托管

页面、脚本、清单、样式、SW 与游戏资源全部走相对路径，可脱离 FastAPI 静态目录运行：

```bash
python tools/build_static.py    # 刷新 catalog.json → 复制 static/ 与 games/ 到 dist/，并审计绝对路径前缀
```

- **Web / CDN / GitHub Pages**：把 `dist/` 内容作为静态目录托管，入口 `dist/static/arcade.html`。
- **桌面壳**：`desktop.py` 直接加载打包进包内的 `static/arcade.html`，不起服务、不监听端口；`games/` 随包分发。

## 更新通道（唯一联网项）

清单样例见 `static/latest.json.example`，本机默认清单 `static/latest.json`。版本比对（`planUpdate`）、清单校验（`validateUpdateManifest`）、字节数与 SHA-256 完整性校验（`checkIntegrity`）在 `arcade-core.js`：

- 有可用更新时，`size` + `sha256` 为必填，缺失判非法；已是最新可豁免。
- 流程：检查更新 → 下载 → 校验 → 写入 IndexedDB 持久化暂存 → 启动回显待安装版本；旧版壳缓存保留用于回滚。
- 桌面包整包替换 / 回滚由安装器承接；浏览器沙箱内不就地替换自身资源。
- 通道上不放任何用户档案、分数、评论、会话或进度。

## 触控与可访问性

详情页带虚拟方向键 / 动作键（转发按键到 iframe）；封面懒加载 + 异步解码；提供跳到主内容链接、按钮 aria-label 与键盘可达焦点。真机（手机 / 平板）手感与对比度走查为待验项。

## 文档索引

| 文档 | 内容 |
| --- | --- |
| [`docs/开发记录.md`](docs/开发记录.md) | 开发阶段、提交历史、关键决策（ADR）、质量指标演进 |
| [`docs/后期方向展望.md`](docs/后期方向展望.md) | 近期收尾项、中期打磨、远期暂缓方向、风险与边界 |
| [`docs/AI开发对话总结记录.md`](docs/AI开发对话总结记录.md) | AI 辅助开发的对话主线、关键问答、落地情况与遗留边界 |
| [`docs/deployment.md`](docs/deployment.md) | 容器化部署、持久化、健康检查、反向代理、备份回滚、环境能力矩阵 |
| [`docs/retro/2026-12-03-mvp.md`](docs/retro/2026-12-03-mvp.md) | MVP 阶段复盘快照（历史归档） |
| [`games/README.md`](games/README.md) | 游戏 manifest 字段、接入流程与错误说明 |

## 仓库说明

- 根目录 `index.html` 是项目介绍页（CRT 风格），同时作为 GitHub Pages 站点页面。
- `templates/index.html` 是平台运行时的首页（由 FastAPI 渲染），二者用途不同。

## 许可

示例游戏均为自制或采用开源协议素材，可自由学习、二次开发与部署；详见 [`LICENSE`](./LICENSE)。
