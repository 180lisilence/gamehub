# 游戏库目录（games/）

平台与游戏本体完全解耦：**加一款游戏 = 新建一个文件夹 + 写一份 `manifest.json`**，平台代码零改动，访问 `/reload` 后自动出现在首页、分类、标签与搜索中。

## 一、最快上手（脚手架）

```bash
# 交互式填写，自动生成目录、index.html、manifest.json
python tools/new_game.py

# 或一行命令直接生成
python tools/new_game.py --id brick --title "打砖块" \
    --categories "街机,休闲" --tags "反应,单机" --description "接球反弹消砖"
```

生成后：把游戏本体写进 `index.html`，缩略图命名 `thumb.png`，再访问 `/reload` 即可。

也可复制模板目录 `_template/` 改名后手动填写。

## 二、目录与文件约定

```
games/<game_id>/
├── manifest.json     # 游戏元数据（必填）
├── index.html        # 游戏本体（entry 指向的入口）
└── thumb.png         # 缩略图（建议 480×300，PNG；缺图会显示字符占位）
```

- `entry` 可指向文件夹内任意 HTML 文件；游戏可自带 js/css，相对路径引用。
- 缩略图路径相对游戏文件夹；文件不存在时平台用占位图兜底，不影响加载。
- 文件夹名与 `id` 建议保持一致；`id` 全局唯一，重复时后扫描到的覆盖前者。

## 三、manifest.json 字段

| 字段 | 必填 | 类型 | 默认 | 说明 |
|---|---|---|---|---|
| `id` | 是 | 字符串 | — | 全局唯一标识，英文/数字 |
| `title` | 是 | 字符串 | — | 展示标题 |
| `version` | 否 | 字符串 | `"1.0.0"` | 版本号 |
| `categories` | 否 | 字符串数组 | `[]` | 分类，如 `["休闲","解谜"]` |
| `tags` | 否 | 字符串数组 | `[]` | 标签，如 `["数字","益智"]` |
| `rating` | 否 | 数字 | `0` | 展示评分（0–5） |
| `age_rating` | 否 | 字符串 | `"全年龄"` | 适龄分级文案 |
| `description` | 否 | 字符串 | `""` | 玩法一句话介绍，参与搜索 |
| `entry` | 否 | 字符串 | `"index.html"` | 入口 HTML 文件名 |
| `thumbnail` | 否 | 字符串 | `""` | 缩略图文件名（相对本目录） |
| `featured` | 否 | 布尔 | `false` | 是否进入推荐位 |
| `type` | 否 | `"html"` / `"exe"` | `"html"` | `html` 浏览器内嵌；`exe` 本地拉起程序 |
| `exe` | 否 | 字符串 | `""` | `type=exe` 时的程序路径（相对本目录或绝对路径） |

### 类型说明

- **`html`（默认）**：HTML5 网页游戏，在运行页 iframe 中打开。
- **`exe`**：本地 Windows 程序，点按钮由平台用 `subprocess` 拉起；需在 `exe` 字段填路径。服务器/Web 环境下该类型不可用，会被禁用降级。

## 四、校验规则与常见错误

扫描时每个 manifest 都会被校验，不通过的条目**跳过并记录原因**，不影响其他游戏。

| 现象 | 原因 / 修正 |
|---|---|
| 目录被跳过：`缺少 manifest.json` | 补上 `manifest.json`，或目录名以 `_` 开头作模板 |
| `JSON 解析失败` | manifest 不是合法 JSON，检查逗号、引号、注释 |
| `缺少或非法的 id/title` | `id`、`title` 必填且为非空字符串 |
| `非法 type` | `type` 只能是 `html` 或 `exe` |
| `categories/tags 需为字符串列表` | 写成数组，如 `["休闲"]`，不要写成字符串 |
| `rating 需为数字` | 评分填数字，不要加引号 |
| 游戏没出现在首页 | 查 `/api/games/skipped` 看跳过原因；确认后访问 `/reload` |

## 五、排查接口

- `GET /healthz`：服务与数据库健康状态、已加载游戏数。
- `GET /api/games/skipped`：列出被跳过的目录及原因。

## 六、内容建议

优先选**单文件、无外部依赖**的 HTML5 小游戏，保持「复制即用」；不同分类/标签各放几款，便于验证分类筛选、标签云与分页在真实数据量下的表现。
