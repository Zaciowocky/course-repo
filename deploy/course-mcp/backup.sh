#!/usr/bin/env bash
# 备份中枢数据库：pg_dump 自定义格式（-Fc，可选择性恢复、自带压缩），并清理过期备份。
#
# 用法：backup.sh [环境变量文件]
#   默认读 /etc/course-mcp/course-mcp.env；也可直接在环境里给 COURSE_MCP_DSN。
# 定时（每天 03:17）：
#   17 3 * * * course /opt/course-repo/deploy/course-mcp/backup.sh >> /var/log/course-mcp-backup.log 2>&1
set -euo pipefail

ENV_FILE="${1:-/etc/course-mcp/course-mcp.env}"
if [[ -f "$ENV_FILE" ]]; then
  set -a; source "$ENV_FILE"; set +a
fi

: "${COURSE_MCP_DSN:?需要 COURSE_MCP_DSN}"
BACKUP_DIR="${COURSE_MCP_BACKUP_DIR:-/var/backups/course-mcp}"
KEEP_DAYS="${COURSE_MCP_BACKUP_KEEP_DAYS:-14}"
PG_BIN="${PG_BIN:-}"   # 留空则用 PATH 里的 pg_dump；版本需 ≥ 服务器版本

mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"

stamp="$(date -u +%Y%m%dT%H%M%SZ)"
target="$BACKUP_DIR/course-$stamp.dump"
tmp="$target.partial"

# 先写 .partial，成功后再改名，避免留下半个备份被当成好的
"${PG_BIN:+$PG_BIN/}pg_dump" --format=custom --no-owner --no-privileges \
  --file="$tmp" "$COURSE_MCP_DSN"
mv "$tmp" "$target"
chmod 600 "$target"

# 自检：能列出目录、且包含 accounts 与 audit_log 两张表，才算有效备份
listing="$("${PG_BIN:+$PG_BIN/}pg_restore" --list "$target")"
for table in accounts audit_log reports; do
  grep -q "TABLE DATA public $table " <<<"$listing" \
    || { echo "[backup] 备份缺少表 $table：$target" >&2; exit 1; }
done

# 清理过期备份（只动本脚本产生的文件）
find "$BACKUP_DIR" -maxdepth 1 -name 'course-*.dump' -mtime "+$KEEP_DAYS" -print -delete \
  | sed 's/^/[backup] 已清理过期备份 /'

echo "[backup] 完成 $target ($(du -h "$target" | cut -f1))"
