# 部署指南

## 一、容器化启动（推荐）

前置：Docker + Docker Compose。

```bash
# 构建并后台启动
docker compose up -d --build

# 查看健康状态
docker compose ps
curl http://127.0.0.1:8000/healthz
```

停止 / 重建：

```bash
docker compose down
docker compose up -d --build
```

## 二、持久化数据

`docker-compose.yml` 已把两个目录挂载到宿主机，**容器重建不丢数据**：

| 容器路径 | 宿主机目录 | 内容 |
|---|---|---|
| `/app/games` | `./games` | 游戏库（可热增游戏） |
| `/app/data` | `./data` | SQLite 热度统计 `stats.db` |

备份时至少打包 `data/stats.db`；游戏库纳入版本管理或单独备份。

## 三、健康检查与监控

- 探活接口：`GET /healthz`，返回 `{"status":"ok","games":N,"db":true}`。
- Compose 已配容器级 healthcheck；外部可用 UptimeRobot 等免费监控周期性访问 `/healthz`。
- 部署后确认：公网域名可访问、HTTPS 正常、重启容器后热度数据仍在。

## 四、反向代理与 HTTPS

单机 VPS 推荐 Caddy，自动签发证书并强制跳转 HTTPS（示例 Caddyfile）：

```
game.example.com {
    reverse_proxy 127.0.0.1:8000
}
```

- HTTP 自动升级到 HTTPS；证书自动续期。
- 若用 Nginx，需配置 `proxy_pass` 到 `127.0.0.1:8000` 并自行申请证书。

## 五、备份策略

仓库自带备份脚本 `ops/backup.sh`：打包 `data/stats.db` 与 `games/`，保留最近 14 天。

```bash
# 手动备份
bash ops/backup.sh

# 定时备份（crontab 示例，每天凌晨 3 点）
0 3 * * * cd /opt/terminal-arcade && bash ops/backup.sh
```

部署与探活脚本：

```bash
bash ops/deploy.sh    # git pull + compose 重建 + 探活
bash ops/health.sh    # 单独探活 /healthz
```

建议把备份目录同步到对象存储或另一台机器。

## 六、回滚方案

1. 每次发布给镜像打明确标签，如 `terminal-arcade:v1.0.0`、`terminal-arcade:v1.0.1`。
2. 保留上一稳定版本镜像，不就地覆盖 `latest`。
3. 回滚：修改 `docker-compose.yml` 镜像标签为上一稳定版，重启服务：

```bash
docker compose pull   # 若用仓库镜像
docker compose up -d
```

4. 数据库向后兼容；若新版本改了表结构，先备份再升级，回滚前恢复对应备份。

## 七、运行环境能力矩阵

不同环境支持的游戏类型不同，避免「点了没反应」。

| 环境 | `type=html` | `type=exe` | 说明 |
|---|---|---|---|
| 浏览器 / Web 服务器 | ✅ | ❌ 禁用降级 | 服务器无本地程序可拉起，EXE 类型不展示启动按钮 |
| 桌面 Web 套壳（本地） | ✅ | ✅ | 本机可拉起本地程序 |
| PyQt6 原生窗口（实验） | ✅ | ⚠️ 未接入 | 已降级归档，不随主线演进 |

> EXE 路径必须在允许目录内，禁止路径穿越；Web 环境下后端不提供 `/launch` 对 EXE 的实际拉起能力。

## 八、常见问题

- **加了游戏不显示**：访问 `/reload`，再查 `/api/games/skipped` 看校验原因。
- **热度数据丢失**：确认 `./data` 挂载生效，`data/stats.db` 在宿主机存在。
- **端口占用**：修改 compose 左侧端口映射，如 `"8080:8000"`。
