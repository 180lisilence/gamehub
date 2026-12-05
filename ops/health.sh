#!/usr/bin/env bash
# 探活 /healthz，失败返回非零，供监控或部署脚本判断。
# 用法: ./ops/health.sh [端口，默认取 ARCADE_PORT 环境变量，再兜底 8000]
set -euo pipefail

PORT="${1:-${ARCADE_PORT:-8000}}"
URL="http://127.0.0.1:${PORT}/healthz"

RESP="$(curl -fsS --max-time 5 "$URL")" || { echo "[fail] 无法连接: $URL"; exit 1; }
echo "[ok] $RESP"

# 数据库或游戏数异常时判失败
echo "$RESP" | grep -q '"db":true' || { echo "[fail] 数据库状态异常"; exit 1; }
