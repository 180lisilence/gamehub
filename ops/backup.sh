#!/usr/bin/env bash
# 备份热度数据库与游戏库，打包到 backups/，保留最近 14 天。
# 用法: ./ops/backup.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKUP_DIR="$ROOT/backups"
mkdir -p "$BACKUP_DIR"

STAMP="$(date +%Y%m%d-%H%M%S)"
ARCHIVE="$BACKUP_DIR/arcade-$STAMP.tar.gz"

tar -czf "$ARCHIVE" -C "$ROOT" data/stats.db games

# 清理 14 天前的旧备份
find "$BACKUP_DIR" -name 'arcade-*.tar.gz' -mtime +14 -delete

echo "[ok] 备份完成: $ARCHIVE"
