#!/usr/bin/env bash
# 从 backup.sh 产生的备份恢复数据库。会覆盖当前库里的同名表，必须显式加 --yes。
#
# 用法：restore.sh <备份文件> --yes [环境变量文件]
# 建议步骤：停服务 → 恢复 → 起服务 → 用 rehearse.py check 或 /readyz 核对
#   sudo systemctl stop course-mcp
#   restore.sh /var/backups/course-mcp/course-20261208T031700Z.dump --yes
#   sudo systemctl start course-mcp
set -euo pipefail

dump="${1:?用法：restore.sh <备份文件> --yes [环境变量文件]}"
confirm="${2:-}"
ENV_FILE="${3:-/etc/course-mcp/course-mcp.env}"

if [[ "$confirm" != "--yes" ]]; then
  echo "恢复会覆盖当前数据库中的同名表。确认请加 --yes。" >&2
  exit 2
fi
[[ -f "$dump" ]] || { echo "找不到备份文件：$dump" >&2; exit 1; }
if [[ -f "$ENV_FILE" ]]; then
  set -a; source "$ENV_FILE"; set +a
fi
: "${COURSE_MCP_DSN:?需要 COURSE_MCP_DSN}"
PG_BIN="${PG_BIN:-}"

# --clean --if-exists：先删同名对象再建；单事务，失败则整体回滚，不留半恢复的库
"${PG_BIN:+$PG_BIN/}pg_restore" --clean --if-exists --no-owner --no-privileges \
  --single-transaction --exit-on-error --dbname="$COURSE_MCP_DSN" "$dump"

echo "[restore] 已从 $dump 恢复"
