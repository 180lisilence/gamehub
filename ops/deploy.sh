#!/usr/bin/env bash
# 部署/更新：拉取代码并以 Compose 重建容器，随后探活。
# 用法: ./ops/deploy.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "[1/3] 拉取最新代码"
git pull --ff-only

echo "[2/3] 重建并启动容器"
docker compose up -d --build

echo "[3/3] 健康检查"
bash ops/health.sh

echo "[ok] 部署完成"
