# TERMINAL ARCADE 下一步开发方向调研（2026-12-05）

> 范围：仅针对本工程（FastAPI + Jinja2 + SQLite 纯网站，仓库 `180lisilence/gamehub`）。
> 基线现状：manifest 驱动扫描与校验；分类/标签/搜索/排序/分页；缩略图；热门与最近游玩排序；日聚合统计；短窗去重；CSP 与安全头；EXE 路径防穿越；webview 桌面套壳；Docker/CI/覆盖率门禁；49 条测试、覆盖率约 94%；9 款 HTML5 + 1 个占位演示。
> 本文结论来自同类上线产品、自托管启动器与公开技术资料的对标，按「价值 × 与现有栈契合度」分级，不代表必须全部实现。

## 一、同类对标摘要

| 对标对象 | 可借鉴点 |
| --- | --- |
| Fluby（HTML5 游戏门户） | 全球排行榜、成就体系、跨设备云存档、评分/评论/收藏分享、暗色主题与移动端适配 |
| Kongregate（经典独立游戏社区） | 用户档案、好友/社群、成就徽章、高分榜、每周活动；徽章带来跨站成长感 |
| Retro GameHub（Next.js + Supabase） | 评论与分数落 Postgres、RLS 行级安全、点赞自增、排行榜路由；前端按 hook 封装每款游戏状态 |
| ArcadeFi（开源街机平台方案） | 实时多人、成就与排行榜、跨设备云存档、按游玩历史的个性化推荐、主题/音效、社区中枢 |
| GameVault（自托管游戏库） | 多用户与社交、游玩时长与进度跟踪、自动元数据/封面补全、Docker 轻量部署 |
| Drop（开源自托管 Steam 替代） | 富元数据编辑、商店式浏览与收藏合集、简单账号/SSO、公告动态、自动拉取外部元数据 |
| RomM（自托管 ROM 管理器） | 元数据富化、浏览器内直接游玩、按角色分享、Docker 部署；技术栈含 Python/FastAPI/Vue |
| playR（家用通用启动器） | 评分/清单/状态/筛选/统计、自托管 Docker、设备一次性授权码入网 |
| Enjoy4Fun / 中文小游戏站 | 可选账号保存进度、收藏、按历史推荐；按热度/更新时间/评分/人数组合筛选；热门榜基于时长/通关率/分享；模糊搜索；近 7 天历史；本地资源缓存策略 |
| 游戏 SDK（坚果游戏 postMessage 方案） | iframe 与宿主页用 postMessage 回传 ready/start/heartbeat/score/gameOver；身份补全与落库留在宿主页和后端；校验 iframe origin；游戏内不放管理令牌 |

## 二、方向清单（编号）

优先级：**P0** 近期高价值、低成本、贴合现有无账号 SQLite 栈；**P1** 中期；**P2** 远期或较重。

| 编号 | 方向 / 功能 | 价值与同类参照 | 技术落点（现有栈） | 优先级 | 依赖 / 风险 |
| --- | --- | --- | --- | --- | --- |
| 1 | 收藏夹 + 最近游玩记录 | Enjoy4Fun、中文站：收藏与近 7 天历史提升回访；当前仅有全局热度，缺个人维度 | 前端 localStorage 起步（key 按 game_id 存收藏与最近时间戳）；详情页/列表加收藏按钮；最近游玩独立区块 | P0 | 纯浏览器侧，清缓存会丢；跨设备同步需等账号体系（见 8、11） |
| 2 | 每游戏最高分 / 最简排行榜 | Fluby、Kongregate、Retro GameHub：高分竞争是街机类核心回访动力 | 新增 `scores(game_id, player_name, score, created_at)` 表，索引 `(game_id, score DESC)`；匿名昵称 + 服务端提交接口 + 限流；Top N 分页读取 | P0 | 必须服务端校验分数与频率，禁止前端直写表；防刷与昵称过滤需先行设计 |
| 3 | 游戏事件回传通道（postMessage SDK）+ 游玩时长统计 | 坚果游戏 SDK：ready/start/heartbeat/score/gameOver 事件；支撑准确时长与完局统计 | 宿主 `game.html` 监听 `message` 并校验 origin；提供极简内联 SDK（加载即上报 ready）；心跳/完局落库，扩展现有 `stats_daily` | P0 | iframe sandbox 需放行必要能力；事件协议要版本化；游戏侧需配合接入，老游戏可空转 |
| 4 | 相似游戏与内容推荐 | NXTO、Foojay：标签/分类重合 + 偏好加权的内容型相似；详情页「相似推荐」 | 纯后端加权：分类/标签 Jaccard 重合度 × 评分 × 热度排序；详情页与首页「猜你喜欢」区块 | P0 | 标签质量决定效果；先不引入协同过滤或向量 |
| 5 | PWA 可安装 + 离线缓存壳 | MDN/行业实践：静态壳可离线打开，封面与静态资源加速 | 加 `manifest.webmanifest` + 图标；Service Worker 分层缓存：静态/封面 cache-first，HTML/API network-first，写入与鉴权 network-only；离线兜底页 | P0 | 需 HTTPS（生产反代已具备）；SW 缓存版本号与失效清理；游戏本体大资源不预缓存 |
| 6 | 成就 / 徽章 / 等级体系 | Kongregate、Fluby、Trophy：徽章制造跨局成长感；游戏化数据需事件 + 定义 + 聚合分层 | 表：`achievements`（定义）、`events`（事件流水，按时间分区/索引）、`user_achievements`（聚合去重）；排行榜与进度读预计算表；索引 `(user_id, ts)`、`(game_id, achievement_id)` | P1 | 规模上来后避免热路径多表 join；先去重聚合读，事件异步派生；依赖 2 的身份基础 |
| 7 | 评分与评论 | Fluby、Retro GameHub：评分/评论辅助决策并产生内容 | 新增 `reviews(game_id, player_name, rating, comment, created_at)`；列表分页；服务端校验评分范围与长度；防刷限流 | P1 | 需内容审核或占位过滤；匿名场景下昵称与评论需限流防刷 |
| 8 | 云存档 / 跨设备同步 | ArcadeFi、Bugnet：localStorage 适合 <1MB 小存档，大存档走 IndexedDB；版本号迁移；配额错误兜底；可导出备份 | 先在前端做存档版本化 + 导出/导入 JSON；账号体系就绪后补 `/api/saves` 云端同步与冲突合并 | P1 | 无账号前不做云端；存档 schema 必须带版本；浏览器存储可被回收，需提示导出 |
| 9 | 个人画像与「下一款玩什么」 | NXTO：待玩/在玩/通关/弃坑状态 + 基于完玩与评分的口味画像；Foojay：偏好权重随互动调整 | 本地状态机（Backlog/Playing/Done/Dropped）+ 收藏/评分/游玩记录加权；内容型推荐排序；「继续玩」「推荐下一款」入口 | P1 | 依赖 1、7 的个人信号；冷启动用热门 + 标签兜底 |
| 10 | 运营分析面板 | GameVault、中文站：时长/完局/留存/热门趋势；现有 `stats_daily` 已有日聚合底座 | 扩展事件流水：开始/完局/时长/最高分；后台页按游戏/日期聚合：场次、时长、完局率、回访留存、趋势曲线；管理令牌鉴权 | P1 | 数据口径需先定义；面板走内网/令牌保护；不做对外公开 |
| 11 | 多用户账号 + 角色 / SSO + 设备授权 | Drop、GameVault、playR：简单账号或接 SSO；自托管场景设备授权码入网 | 账号表 + 会话 token；角色（访客/管理员）；可选接入已有 OIDC/SSO；新设备一次性授权码 | P2 | 鉴权、密码/会话安全、CSRF/CORS 是新攻击面；会影响现有全部路由的身份判断 |
| 12 | 实时多人 / 对战 | ArcadeFi：实时多人、房间与匹配是后期重体验 | WebSocket（FastAPI WebSocket 路由）；房间/匹配/状态同步；先做同屏异步比分，再上实时同步 | P2 | 并发与状态一致性成本高；需要连接管理、断线重连与防作弊；与单机目录解耦 |
| 13 | 元数据与封面自动补全 | RomM、GameVault、Drop：从外部源拉取简介、封面、玩法时长；减少手工维护 | 离线导入脚本：拉取外部元数据写入 manifest/缓存封面；本工程为本地自有游戏，外部源仅作可选参考 | P2 | 版权与来源合规；外部源可用性与字段映射；封面需本地落盘避免外链失效 |
| 14 | 游戏提交与审核工作流 | Fluby 开发者生态、门户 CMS：提交 → 审核 → 上架/下架 | 提交入口（包/目录 + manifest）、审核状态机（待审/通过/驳回）、上下架与跳过项联动；审核接口受管理员令牌保护 | P2 | 内容安全校验、资源隔离与配额；当前单主人目录模式下优先级低 |
| 15 | 语义相似与 AI 心情推荐 | ArcadeFi/NXTO：按心情生成 2–3 个推荐并给理由；向量语义补足标签字面重合 | 积累游玩与评分数据后，引入 embedding 做标题/描述向量相似；轻量规则兜底；理由文案模板化 | P2 | 依赖数据量与模型/向量存储；先做内容加权，勿过早引入 ML 基础设施 |
| 16 | 移动端触控与性能打磨 | LittleJS（鼠标/键盘/手柄/触屏 + 虚拟方向键）、Enjoy4Fun 移动优先；懒加载与资源优化 | 触屏控件/虚拟方向键适配；缩略图懒加载与响应式尺寸；字体/图标预连接；可访问性（焦点、对比度、字号）；首屏资源体积审计 | P2 | 需真机回归；触屏交互与桌面键盘两套输入要抽象；当前已有响应式基础 |

## 三、建议的分阶段路线

### 阶段一（P0，先补齐个人维度与竞争闭环）
1. 收藏夹 + 最近游玩（localStorage）。
2. 最简排行榜：分数表 + 服务端提交校验 + 限流 + Top N。
3. postMessage 事件通道：ready/start/heartbeat/score/gameOver，先打通时长与完局。
4. 标签/分类重合的相似推荐区块。
5. PWA manifest + Service Worker 离线壳与分层缓存。

### 阶段二（P1，成长体系与运营可见性）
6. 成就/徽章/等级（事件表 + 聚合表 + 预计算排行）。
7. 评分与评论（限流 + 分页 + 审核占位）。
8. 存档版本化与导出/导入；账号就绪后接云同步。
9. 个人画像、游戏状态机与「下一款玩什么」。
10. 内部分析面板（时长/完局/留存/趋势，令牌保护）。

### 阶段三（P2，规模化与社交化）
11. 账号体系、角色与可选 SSO/设备授权。
12. 实时多人（WebSocket）。
13. 元数据/封面可选自动补全。
14. 提交审核工作流。
15. 语义/AI 推荐（数据积累后）。
16. 触控与性能专项打磨。

## 四、技术约束与安全要点

- **排行榜/评分必须服务端可信**：身份识别、分数校验、频率限制在后端完成；前端只提交，不直接写分数字段表；读取按 `game_id + score` 索引排序分页。
- **postMessage 安全**：接收方校验 `event.origin`；子帧 ready 后再发消息；管理令牌/管理 API 不得出现在游戏侧代码；宿主 RPC 二次校验来源。
- **存档与 schema 版本化**：本地存档带版本号以便迁移；新 SQLite 表走显式建表/迁移，避免依赖裸 `CREATE IF NOT EXISTS` 掩盖结构变更。
- **缓存分层**：带哈希/封面等不可变资源 cache-first；HTML 导航与用户相关 API network-first 并回退缓存；POST/鉴权/支付类写入 network-only，不入缓存。
- **推荐先内容后协同**：先用标签/分类/评分/热度的规则加权；协同过滤、向量语义待交互数据积累后再上，避免过早引入 ML 基础设施。
- **数据口径先行**：时长、完局、留存等指标在写分析面板前先统一定义，避免口径漂移。

## 五、参考来源

- Fluby 功能介绍：https://fluby.com/about/
- Kongregate 社区与成就体系：https://kongregate.gitlab.io/
- Retro GameHub 架构（Supabase/Postgres/RLS/排行榜）：https://callejaj.github.io/retro-gamehub/
- ArcadeFi 开源街机平台方案：https://dorahacks.io/build/26734/
- GameVault 自托管游戏库：https://gamevau.lt/
- Drop 开源自托管游戏管理器：https://droposs.org/
- RomM 自托管 ROM 管理器（FastAPI 技术栈）：https://openaltfinder.com/tools/romm
- MyHomeGames 个人收藏管理：https://myhomegames.vige.it/
- playR 家用通用启动器：https://playrgameslauncher.com/en/index.html
- Enjoy4Fun 门户体验：https://buzzinsider.co.uk/enjoy4fun/
- 中文小游戏站筛选/榜单/历史/缓存策略：https://www.javascript.cn/article/914584/
- 坚果游戏 Web 游戏 SDK（postMessage 事件协议）：https://nutwg.com/game-sdk
- MDN postMessage：https://developer.mozilla.org/en-US/docs/Web/API/Window/postMessage
- PWA 分层缓存策略：https://www.infodivelabs.com/blog/progressive-web-apps-guide
- PWA 核心技术（SW/Manifest/HTTPS/后台同步）：https://stackpractices.com/guides/progressive-web-apps-guide
- Web 游戏存档最佳实践（localStorage/IndexedDB/版本/导出）：https://bugnet.io/blog/game-save-best-practices-web
- 排行榜后端身份与校验要点：https://sprixen.com/blog/add-leaderboards-cloud-save-vibe-coded-game
- 游戏化/排行榜数据架构（事件流水/索引/预计算/最终一致）：https://trophy.so/blog/technical-architecture-scalable-gamification
- 内容型推荐与偏好加权：https://foojay.io/today/building-a-personalized-content-delivery-system/
- 内容过滤 vs 协同过滤 vs 混合推荐：http://raw.githubusercontent.com/alirezadir/AIMLInterviews/main/src/MLSD/mlsd-game-recom.md
- NXTO 库存画像/相似游戏/心情推荐：https://nxto.app/
- LittleJS 多输入（键鼠/手柄/触屏/虚拟按键）：https://killedbyapixel.github.io/LittleJS/
