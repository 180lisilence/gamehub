#!/usr/bin/env bash
# 备份热度数据库与游戏库，打包到 backups/，保留最近 14 天。
# 用法: ./ops/backup.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKUP_DIR="$ROOT/backups"
mkdir -p "$BACKUP_DIR"

STAMP="$(date +%Y%m%d-%H%M%S)"
ARCHIVE="$BACKUP_DIR/arcade-$STAMP.tar.gz"

# 数据库可能尚未生成（首次运行/全新部署），缺失时跳过，避免 set -e 下 tar 直接失败。
TAR_ARGS=("games")
DB_FILE="$ROOT/data/stats.db"
[ -f "$DB_FILE" ] && TAR_ARGS+=("data/stats.db")
[ -f "$DB_FILE-wal" ] && TAR_ARGS+=("data/stats.db-wal")
[ -f "$DB_FILE-shm" ] && TAR_ARGS+=("data/stats.db-shm")

tar -czf "$ARCHIVE" -C "$ROOT" "${TAR_ARGS[@]}"

# 清理 14 天前的旧备份
find "$BACKUP_DIR" -name 'arcade-*.tar.gz' -mtime +14 -delete

echo "[ok] 备份完成: $ARCHIVE"
