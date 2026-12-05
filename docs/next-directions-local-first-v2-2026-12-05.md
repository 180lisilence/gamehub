# 本地优先方向规划 v2：运行期零后端，服务器仅做更新分发（2026-12-05）

> 配套文档：`next-directions-2026-12-05.md`（通用对标）、`next-directions-local-first-2026-12-05.md`（初版约束与迁移步骤）。
> 本文是在**已落地一轮代码**之后的修订版：先记录当前基线，再给出剩余下一步方向、本地实现要点与验收标准。
> 工程：TERMINAL ARCADE 终端街机（仓库 `180lisilence/gamehub`）。

## 一、结论先行

主方向不变：**把「服务端渲染 + 服务端 SQLite」收敛为「本地优先（local-first）的静态包 / 本地桌面壳」**。

- 运行期**不启动常驻后端**，不请求任何在线 API；目录、筛选、搜索、排序、推荐、收藏、最近游玩、分数、成就、存档全部在本机完成。
- 联网只保留一件事：**更新分发**——版本清单、更新包、哈希/签名校验。通道上不放任何用户档案、分数、评论、会话或进度。
- 现有 FastAPI + Docker 形态保留为**可选自托管 / 开发调试**，默认分发包不包含、不启动后端进程。

## 二、当前基线快照（本轮已落地）

| 编号 | 模块 | 文件 | 状态 | 说明 |
| --- | --- | --- | --- | --- |
| B1 | Python 纯内核 | `core/kernel.py` | 已完成 | 过滤/搜索/排序/聚合/相似/分页，不依赖 FastAPI/SQLite；registry 委托内核，API 兼容 |
| B2 | 清单构建脚本 | `tools/build_catalog.py` | 已完成 | 构建期离线扫描校验 `games/`，产出 `static/catalog.json`，跳过原因随清单带出；剔除运行时热度字段 |
| B3 | 静态目录清单 | `static/catalog.json` | 已完成 | 10 款条目；含分类/标签/评分/封面/入口/类型/占位/可执行标记 |
| B4 | JS 本地内核 | `static/js/arcade-core.js` | 已完成 | 浏览器/Node 共用：过滤/搜索/排序/聚合/相似/分页 + 本地存储适配器（可注入后端，损坏降级） |
| B5 | 静态前端应用 | `static/js/arcade-app.js`、`static/arcade.html` | 已完成 | 读 `catalog.json` 本地检索；哈希路由列表/详情；收藏、最近游玩落 localStorage；详情页相似推荐 |
| B6 | 本地收藏/最近游玩 | localStorage 键 `arcade_fav:v1`、`arcade_recent:v1` | 已完成 | 收藏切换/只看收藏；进入即次数 +1、刷新时间戳；最热按本机次数、最近按时间倒序 |
| B7 | 测试与 CI | `tests/test_kernel.py`、`tests/test_build_catalog.py`、`tests/js/arcade-core.test.mjs`、`.github/workflows/ci.yml` | 已完成 | Python 63 passed / 覆盖率 93.83%；Node 19 passed；CI 接入 ruff + pytest + node --test + 静态打包审计 |
| B8 | 可选自托管后端 | `app.py`、`core/registry.py`、`core/stats.py`、`desktop.py` | 部分改造 | FastAPI 路由与服务端 SQLite 暂留作开发/自托管；`desktop.py` 已去服务化，直接加载本地静态入口，不再起 uvicorn 线程/监听端口 |

**1–12 方向已落地**：本地最高分/成就/存档、游戏事件本地闭环、PWA 离线壳、桌面壳去服务化、更新通道、纯静态打包路径；13–14（跨设备云同步、多人/社区/SSO/在线推荐）远期暂缓。

### 2.1 本轮编号 1–12 落地状态（2026-12-05 续做）

> 回归基线：`ruff` 全过；`pytest` 63 passed / 覆盖率 93.83%；Node 20 passed。

| 编号 | 方向 | 落地情况 | 残留缺口 |
| --- | --- | --- | --- |
| 1 | 事件桥接 + 本机最高分 | 已落地：`parseGameMessage` 白名单校验类型/`gameId`/分数；`recordScore` 写本机最高分；`gameover` 结算场次；9 款游戏接入 ready/start/score/gameover 上报与 `arcade:save/load` 存档闭环；关页/切后台兜底结算场次 | 时长仍无心跳，精度按离开/切换节点采样 |
| 2 | PWA manifest + SW | 已落地：`static/manifest.webmanifest`、`static/sw.js`（壳预缓存、静态 cache-first、导航 network-first 回退壳、保留上一版缓存用于回滚）；`offline.html` 离线提示页；boot 后注册 SW，失败静默 | 游戏大资源按需运行时缓存，未强制预缓存 |
| 3 | 桌面壳去服务化 | 已落地：`desktop.py` 加载 `static/arcade.html` 本地 file URI；`DesktopApi.launch_exe` 经 webview JS 桥接通前端「启动 EXE」按钮；路径防穿越；无线程/端口/uvicorn；spec 仅打包 `static/`、`games/` 与 webview 依赖 | 桌面包整包替换/回滚由安装器后续承接；EXE 拉起未在真机验证 |
| 4 | 本地成就 / 进度 | 已落地：`ACHIEVEMENT_DEFS` + `evaluateAchievements`，解锁快照持久化、随导出备份 | 暂用 localStorage 存成就（未上 IndexedDB）；成就集较少，后续可扩充 |
| 5 | 个人评分 + 状态机 | 已落地：1–5 本机评分；状态 待玩/在玩/通关/弃坑；列表按状态筛选 | 无他人评价（按约束取消） |
| 6 | 存档版本化 + 导出/导入 | 已落地：按游戏存存档快照；`DATA_SCHEMA = arcade-local/v1`；`exportData`/`importData` 校验 schema、损坏不覆盖；壳与 9 款游戏经 `arcade:load/save/save-ok` 闭环恢复进度 | 存档仍在 localStorage，未做多槽位/校验和；大体积存档后续转 IndexedDB/OPFS |
| 7 | 本机统计面板 | 已落地：`summarizeStats` 聚合场次/时长/完局/最近回访，纯本机 | 时长依赖心跳/离开结算，精度受游戏上报影响 |
| 8 | 本地画像推荐 | 已落地：`recommendNext` 按收藏/在玩/通关/本机次数/评分加权；冷启动评分兜底；排除占位 | 纯本地规则，不接在线模型（按约束暂缓） |
| 9 | 触控 / 懒加载 / 性能 / 可访问性 | 已落地：详情页虚拟方向键/动作键转发 keydown/keyup 到 iframe；搜索输入防抖；封面 `loading="lazy"` + `decoding="async"`；跳到主内容链接、按钮 aria-label、焦点可达 | 真机（手机/平板）手感与对比度尚未走查；虚拟键位映射按通用方向/确认/跳跃，各游戏可再定制 |
| 10 | 构建期元数据 / 封面离线补全 | 已落地：缺封面条目由 `build_catalog.py` 离线生成 CRT 风格占位 SVG 到 `static/img/covers/<id>.svg`，清单写 `cover` 相对路径；`has_thumbnail` 保留 | 占位图为通用风格；有条件时仍建议为正式游戏补真实封面 |
| 11 | 更新通道落地 | 已落地：`planUpdate` 版本决策（有可用更新强制要求 size+sha256）、`validateUpdateManifest` 校验、`checkIntegrity` 字节数 + SHA-256；前端「检查 → 下载 → 校验 → IndexedDB 持久化暂存」，启动回显待安装版本；旧版壳缓存保留回滚；`latest.json` + 样例 | 签名验签未接入；整包解压替换/回滚由桌面安装器承接；浏览器沙箱不就地替换自身资源 |
| 12 | 纯静态打包与相对路径 | 已落地：`tools/build_static.py` 复制 `static/` 与 `games/` 到 `dist/`，并审计 `/static/`、`/games/` 绝对前缀；`arcade-app.js` 按 `import.meta.url` 推导目录；HTML/CSS/清单/SW 全相对路径；CI 已接入打包 + 路径审计步骤 | 打包未含根介绍页 `index.html`（仅壳与游戏资源） |

## 三、硬约束（所有后续方向必须满足）

1. **运行期零后端**：页面加载后除更新检查外，不发起 `fetch/XHR/WebSocket` 到任何在线地址；检索与数据读写全部本机完成。
2. **数据不出本机**：分数、收藏、最近、成就、存档、状态、个人评分只存本机；不做跨用户聚合、不上报埋点。
3. **服务器唯一职责**：静态版本清单 + 更新包 + 校验材料（SHA-256 / 可选签名）。
4. **离线可用**：除更新检查外，游戏本体与目录浏览在断网时必须可用。
5. **向后兼容**：保留可选自托管模式；新本地能力不破坏现有 FastAPI 路由与现有测试。

## 四、下一步方向总表

> 优先级：**P0**=收尾本地优先最小闭环；**P1**=本地成长体系与备份；**P2**=打磨、打包与更新通道；**远期**=需重新评估是否引入服务端，暂缓。

| 编号 | 优先级 | 方向 | 本地实现要点 | 是否需要服务端 | 验收标准 |
| --- | --- | --- | --- | --- | --- |
| 1 | P0 | 游戏事件本地闭环 + 本地最高分（本机榜） | iframe `postMessage` 桥接 ready/start/heartbeat/score/gameOver；时长、完局、最高分落本机；仅本机排名 | 否 | 游戏内报分后本机榜更新；断网可记分；无任何分数上报 |
| 2 | P0 | PWA 可安装 + 离线缓存壳 | `manifest.webmanifest` + `sw.js` 预缓存应用壳；静态/封面 cache-first，壳 network-first 回退缓存；离线提示页 | 否（SW 离线运行） | 二次进入断网可打开目录并玩已缓存游戏；可安装到桌面/手机 |
| 3 | P0 | 桌面壳去服务化 | `desktop.py` 去掉后台 uvicorn 线程/端口探测，直接加载本地静态产物；保留本机 EXE 拉起与路径防穿越 | 否 | 打包后窗口直接开本地页面，无本地监听端口；EXE 类型仍可本机启动 |
| 4 | P1 | 本地成就 / 徽章 / 进度 | 成就定义快照随清单/内置；进度聚合落 IndexedDB；本地解锁展示，不做云端徽章墙 | 否 | 达成条件后本机解锁；刷新/重启保留；可导出 |
| 5 | P1 | 本地个人评分 + 游戏状态机 | 本机评分（1–5）与状态（待玩/在玩/通关/弃坑）落 localStorage；列表可按状态筛选 | 否 | 评分/状态只在本机；刷新保留；不展示他人评价 |
| 6 | P1 | 本地存档版本化 + 导出/导入 | 存档槽落 IndexedDB，带 schema 版本号；JSON 导出/导入备份；半写损坏可检测降级 | 否 | 换机/清缓存前可导出；导入可恢复；损坏存档不拖垮页面 |
| 7 | P1 | 本机统计面板 | 场次、时长、完局、最近回访只在本机聚合展示；不上传 | 否 | 面板数据与本机记录一致；断网可看 |
| 8 | P1 | 本地画像与「下一款玩什么」 | 基于本机游玩/收藏/评分/状态加权；冷启动用热门 + 标签兜底；纯本地规则，不调模型 | 否 | 推荐随本机行为变化；无在线推理请求 |
| 9 | P2 | 触控 / 懒加载 / 性能 / 可访问性 | 虚拟方向键、封面懒加载、资源预连接、键盘可达与对比度；真机回归 | 否 | 手机/平板可玩；列表滚动不卡顿；可键盘操作 |
| 10 | P2 | 构建期元数据 / 封面离线补全 | 发版前离线脚本固化封面与元数据进清单；运行期不联网拉取素材 | 否 | 新增游戏无封面时由脚本兜底生成；清单离线自洽 |
| 11 | P2 | 更新通道落地 | `latest.json`（版本/构建号/地址/sha256/size/签名/说明）→ 下载校验 → 暂存替换 → 可回滚；只增不改旧包 | **是（唯一联网项）** | 版本比对生效；哈希/签名不符即丢弃；失败回滚旧版；旧包保留 |
| 12 | P2 | 纯静态打包与资源根路径 | 页面/脚本/清单/游戏资源改相对路径；产出可托管到 CDN / GitHub Pages / 桌面包的静态目录 | 否 | 脱离 FastAPI 静态目录也能完整运行；路径不写死 `/static` 绝对前缀 |
| 13 | 远期 | 跨设备云同步 | 先本地写、后台同步；冲突按最后写入或 tombstone 处理 | 是（重新评估） | 暂缓；需要时先单独设计同步层与鉴权 |
| 14 | 远期 | 多人对战 / 社区评论 / 账号 SSO / AI 推荐 | 需 WebSocket 房间匹配、服务端存评论审核、鉴权会话、在线模型 | 是（重新评估） | 暂缓；本地单机优先，不提前引入后端基础设施 |

## 五、分项设计

### 5.1 本地存储分层与 schema 版本

| 数据类型 | 存储选型 | 理由 | 键/库规划 |
| --- | --- | --- | --- |
| 主题偏好、收藏、最近游玩、个人评分、游戏状态 | localStorage | 体量小、读写快、同步 API | 键名带版本号 `arcade_<域>:v1`；迁移时整体换键 |
| 最高分记录、成就进度、存档槽、场次历史 | IndexedDB | 结构化、可索引、容量大、异步不阻塞主线程；支持 Blob | 独立 DB `arcade_local`，对象Store 按域划分；schema 带 `version`，`upgradeneeded` 做迁移 |
| 大体积存档/资源 | IndexedDB / OPFS，桌面壳走文件 | 避开 localStorage 5–10MB 上限 | 记录存档版本号与校验和 |

健壮性要求：
- 所有读写捕获配额/损坏错误并降级提示，不白屏；解析失败回退空默认值（现有收藏/最近已按此实现）。
- 启动后调用 `navigator.storage.persist()` 申请持久化，降低被浏览器回收概率。
- 提供「导出全部数据 JSON / 导入恢复」；IndexedDB 为尽力而为存储，关键数据提示手动备份。
- 本机别名/昵称仅本机保存，不与账号体系绑定。

### 5.2 游戏事件本地闭环（postMessage 协议）

父页面（壳）与游戏 iframe 约定一组本地消息，**不经过任何服务器**：

| 消息类型 | 方向 | 载荷 | 本机处理 |
| --- | --- | --- | --- |
| `arcade:ready` | iframe → 父 | `{gameId}` | 标记游戏就绪，准备计时 |
| `arcade:start` | iframe → 父 | `{gameId}` | 记录场次开始时间 |
| `arcade:heartbeat` | iframe → 父 | `{gameId, t}` | 保活/会话时长累计 |
| `arcade:score` | iframe → 父 | `{gameId, score}` | 刷新当前局分数，更新本机最高分候选 |
| `arcade:gameover` | iframe → 父 | `{gameId, score, won}` | 结算场次：时长、完局、是否通关；写本机榜与统计 |

安全与校验：
- 父页面校验消息来源为当前游戏 iframe、`gameId` 与清单条目一致；忽略未知来源与非法载荷。
- 分数做基本类型/范围校验；占位演示与 EXE 类型不进入分数闭环。
- 现有 HTML5 游戏按需补上报；未上报消息的游戏不报错，仅记场次进入。

### 5.3 本地最高分 / 成就 / 状态 / 存档

- **本地最高分榜**：按 `gameId` 存 `{score, at, won}`，仅本机排序展示；不做全局榜、不设跨用户昵称榜。
- **成就**：定义可内置或随清单附带；进度按事件聚合；解锁标记与进度落 IndexedDB；导出备份包含成就快照。
- **游戏状态机**：待玩 / 在玩 / 通关 / 弃坑，本机可改；详情页与列表筛选复用。
- **存档槽**：按 `gameId` 分槽，存结构化快照（位置/进度/标志位/RNG 种子/版本号）；启动时校验校验和，半写存档回退空槽并提示。

### 5.4 PWA 离线壳

- `manifest.webmanifest`：名称、短名、图标、`start_url`、`display: standalone`、主题色/背景色。
- `sw.js`：
  - `install` 预缓存应用壳（`arcade.html`、CSS、JS、`catalog.json`、图标）。
  - `activate` 清理旧版本缓存；缓存名带版本号。
  - `fetch`：静态资源/封面 cache-first；页面壳 network-first、失败回退缓存；未命中且离线给自定义离线提示。
  - 游戏资源首次游玩后运行时缓存；大资源不强制预缓存，控制包体积。
- 注册时机：页面加载完成后注册 SW；新版本后台缓存，下次进入或用户确认后接管。

### 5.5 桌面壳去服务化

- 移除 `desktop.py` 中的 uvicorn 后台线程、端口选择/探测与 `http://127.0.0.1:<port>` 回路程。
- webview 窗口直接加载本地静态入口（本地文件/资源协议指向 `arcade.html`）；脚本与资源走相对路径。
- EXE 类型游戏仍由本机壳拉起：沿用相对游戏目录、拒绝绝对路径与目录穿越、占位演示禁止启动的规则；启动工作目录设为 EXE 所在目录。
- 打包产物包含静态目录与 `games/`；不再依赖 Python 后端运行时。

### 5.6 更新通道（唯一允许联网的部分）

通道上只放三类静态产物：版本清单、更新包、校验材料。

`latest.json` 建议字段：

| 字段 | 说明 |
| --- | --- |
| `version` / `build` | 语义化版本 + 构建号，用于新旧比较 |
| `channel` | 稳定 / 测试渠道（可选） |
| `url` | 更新包下载地址 |
| `sha256` | 整包哈希，下载后校验，不符即丢弃 |
| `size` | 包字节数，下载前预检 |
| `signature` | 可选：更新包签名；内置公钥验签 |
| `notes` | 更新说明（更新弹窗展示） |
| `forced` | 是否强制更新（可选） |
| `published_at` | 发布时间（RFC 格式，可选） |

流程：比对版本 → 下载 → 核对 `size`/`sha256`（启用签名再验签）→ 暂存区解压到新版本目录 → 保留旧版本目录 → 新版可启动后切指针，失败回滚旧版；**只新增、不覆盖旧包**。PWA 由 SW 负责静态资源刷新；桌面壳负责整包/资源替换与回滚。

## 六、分阶段路线

### 阶段一（P0：补齐本地优先最小闭环）
1. 事件桥接 + 本机最高分（编号 1）。
2. PWA manifest + SW 离线壳（编号 2）。
3. 桌面壳去服务化、加载本地静态产物（编号 3）。

### 阶段二（P1：本地成长体系与备份）
4. 本地成就/进度（编号 4）。
5. 本地评分 + 游戏状态机（编号 5）。
6. 本地存档版本化 + 导出/导入（编号 6）。
7. 本机统计面板（编号 7）。
8. 本地画像与推荐（编号 8）。

### 阶段三（P2：打磨、打包、更新通道）
9. 触控/懒加载/性能/可访问性真机回归（编号 9）。
10. 构建期元数据/封面离线补全（编号 10）。
11. 更新通道：清单 + 哈希/签名 + 暂存替换 + 回滚（编号 11）。
12. 纯静态打包与相对资源路径（编号 12）。

### 阶段四（远期，需重新评估是否引入服务端）
13. 跨设备同步；14. 多人/评论/账号/AI 推荐。

## 七、明确取消 / 暂缓清单

- **全局排行榜**：取消。需要服务端存榜与校验；改本机最高分。
- **社区评论 / 他人评价**：取消。需要服务端存评论与审核；仅保留本机个人评分。
- **多用户账号 / 角色 / SSO**：取消。需要服务端鉴权与会话体系。
- **实时多人 / 对战**：取消。需要 WebSocket 房间、匹配与状态同步。
- **云端存档 / 跨设备同步**：暂缓。先本地存档 + 导出导入；同步层远期单独设计。
- **语义 / AI 心情推荐**：暂缓。先用本地规则加权；在线模型/向量需额外服务与依赖。
- **游戏提交审核工作流**：取消。属服务端社区能力；包内游戏目录随版本包更新即可。

## 八、风险与边界

- **`file://` 限制**：直接双击本地 HTML 可能受 fetch/IndexedDB 限制；PWA 走 https/localhost，桌面壳用本地资源协议规避。
- **本地存储被回收**：IndexedDB 非永久保证；必须有导出备份、损坏降级与持久化申请。
- **静态包体积**：游戏资源与封面随包增大；拆分核心壳与可下载资源，更新包支持增量。
- **更新一致性**：清单、包、哈希/签名三者必须一致；替换前保留旧版可回滚，禁止就地覆盖旧包。
- **离线可用范围**：除更新检查外，游戏本体与目录浏览必须离线；运行期不得依赖任何在线 API。
- **消息安全**：iframe 消息必须校验来源与 `gameId`，避免跨iframe 注入分数或状态。
- **与自托管模式的取舍**：若以后重新需要全局榜、评论、跨设备同步，才再评估常驻服务端；在此之前不提前引入后端基础设施。

## 九、参考来源

### 本地存储 / 游戏存档
- MDN：IndexedDB 基础用法、版本升级与对象Store：https://developer.mozilla.org/en-US/docs/Web/API/IndexedDB_API/Using_IndexedDB
- Simplified Media：浏览器游戏本地状态持久化（刷新/关页不丢，IndexedDB 存档槽）：https://simplified.media/guides/indexeddb-browser-games
- Bugnet：Web 游戏存档最佳实践（localStorage 小数据 / IndexedDB 大数据、版本号迁移、错误降级、文件导出）：https://bugnet.io/blog/game-save-best-practices-web
- DEV：移动端 Web 游戏存储压力（配额回收、`storage.persist()`、校验和防半写）：https://dev.to/ekaputri_game/the-save-file-that-vanishes-storage-pressure-in-mobile-web-games-2c54
- Cinevva：IndexedDB 存读游戏状态与持久化申请：https://app.cinevva.com/zh-CN/tutorials/indexeddb-game-saves

### PWA 离线缓存
- MDN：js13kGames PWA Service Worker 离线实践（应用壳预缓存）：https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Tutorials/js13kGames/Offline_Service_workers
- Microsoft Learn：PWA 最佳实践（离线场景、静态资源预缓存、离线兜底）：https://learn.microsoft.com/el-gr/microsoft-edge/progressive-web-apps/how-to/best-practices
- Journey to Code：游戏站 SW 仅负责启动资源副本，业务规则不进 SW：https://journeytocode.io/a-bookmark-is-not-an-app/

### 桌面自更新 / 校验与回滚
- Tauri Updater：清单字段（version/url/signature/notes）与签名验签：https://tauri.app/zh-cn/v1/guides/distribution/updater/
- Electron autoUpdater：sha256/size 校验、增量补丁、失败回退整包：https://www.electronjs.org/docs/latest/api/auto-updater

### 本地优先 / 静态目录（初版文档已收录）
- SignalDB：Local-First 概念与本地数据库 + 同步引擎模型：https://signaldb.js.org/local-first/
- LogRocket：离线优先前端，IndexedDB/SQLite 与同步队列：https://blog.logrocket.com/offline-first-frontend-apps-2025-indexeddb-sqlite/
- DEV：600 条目录纯前端筛选，构建期产出 `catalogue.json`：https://dev.to/jadeitenotes/client-side-filtering-for-a-600-item-catalogue-url-state-debounce-and-40-lines-of-javascript-2m84
