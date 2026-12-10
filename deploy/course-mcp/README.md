# 中枢服务部署（学校服务器）

这份文档回答：**怎么把 course-mcp 装到一台 Linux 服务器上，让它开机自启、走 HTTPS、每天备份、坏了能恢复。**
假设：Ubuntu 22.04/24.04，有 sudo，仓库放 `/opt/course-repo`，运行用户 `course`。

| 文件 | 作用 |
|---|---|
| `course-mcp.env.example` | 环境变量模板，复制到 `/etc/course-mcp/course-mcp.env` |
| `course-mcp.service` | systemd 单元：开机自启、崩溃 3 秒后重启、日志进 journald |
| `backup.sh` | `pg_dump` 备份 + 自检 + 清理过期备份 |
| `restore.sh` | 从备份恢复（单事务，失败整体回滚，必须加 `--yes`） |
| `rehearse.py` | 部署预演：重启 / 备份 / 清库 / 恢复，19 项自动核对 |

## 1. 装 PostgreSQL 并建库

```bash
sudo apt install -y postgresql python3-venv
sudo -u postgres psql -c "CREATE USER course WITH PASSWORD '换成强密码';"
sudo -u postgres psql -c "CREATE DATABASE course OWNER course;"
sudo -u postgres psql -c "CREATE DATABASE course_rehearsal OWNER course;"   # 预演专用，可丢
```

## 2. 放代码、装依赖

```bash
sudo useradd --system --home /opt/course-repo --shell /usr/sbin/nologin course
sudo git clone https://github.com/Zaciowocky/course-repo.git /opt/course-repo
sudo python3 -m venv /opt/course-repo/.venv
sudo /opt/course-repo/.venv/bin/pip install -r /opt/course-repo/services/course-mcp/requirements.txt
```

## 3. 配置

```bash
sudo mkdir -p /etc/course-mcp
sudo cp /opt/course-repo/deploy/course-mcp/course-mcp.env.example /etc/course-mcp/course-mcp.env
sudo nano /etc/course-mcp/course-mcp.env      # 改数据库密码、种子教师密码（≥12 位）
sudo chown root:course /etc/course-mcp/course-mcp.env && sudo chmod 640 /etc/course-mcp/course-mcp.env
```

`COURSE_MCP_ENV=production` 时服务启动前会自检：没配 PostgreSQL、种子教师密码是默认值或少于 12 位，**直接起不来**，
错误信息会写清楚哪一项不对。

## 4. 上线前先预演

```bash
cd /opt/course-repo
sudo -u course .venv/bin/python deploy/course-mcp/rehearse.py \
  --dsn "postgresql://course:密码@127.0.0.1:5432/course_rehearsal" --wipe-this-database
```

最后一行应是「共 19 项，失败 0 项」。**只对 `course_rehearsal` 跑，它会清空目标库。**
换 PostgreSQL 版本、改表结构之后再跑一次。

## 5. 起服务

```bash
sudo cp /opt/course-repo/deploy/course-mcp/course-mcp.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now course-mcp
curl -s http://127.0.0.1:8000/readyz            # {"status":"ready",...}
journalctl -u course-mcp -f                    # 看日志
```

## 6. HTTPS

uvicorn 只监听 127.0.0.1，对外由反向代理终结 TLS。用 Caddy 最省事（自动申请证书）：

```
# /etc/caddy/Caddyfile
course.学校域名.edu.cn {
    reverse_proxy 127.0.0.1:8000
}
```

只能用校内地址、申请不到公网证书时，找学校网络中心要证书，或在 nginx 里配学校的证书；
**不要让学生在明文 HTTP 上登录。**

## 7. 每天备份

```bash
sudo mkdir -p /var/backups/course-mcp && sudo chown course:course /var/backups/course-mcp
echo '17 3 * * * course /opt/course-repo/deploy/course-mcp/backup.sh >> /var/log/course-mcp-backup.log 2>&1' \
  | sudo tee /etc/cron.d/course-mcp-backup
sudo touch /var/log/course-mcp-backup.log && sudo chown course /var/log/course-mcp-backup.log
```

- 备份是 `pg_dump -Fc`，先写 `.partial` 成功再改名；写完会自检必须包含 `accounts`、`reports`、`audit_log`。
- 默认保留 14 天。**备份和数据库在同一块盘上等于没备份**：每周把 `/var/backups/course-mcp` 拷到另一台机器或学校网盘。
- 备份里有密码哈希和学生学习数据，权限是 600，拷走时同样要保密。

## 8. 恢复

```bash
sudo systemctl stop course-mcp
sudo -u course /opt/course-repo/deploy/course-mcp/restore.sh \
  /var/backups/course-mcp/course-20261208T031700Z.dump --yes
sudo systemctl start course-mcp
```

恢复后注意两件事：

1. **备份时刻之后的数据会丢失**（上报、改密、删除）。学生端离线补报沿用原 `report_id`，重新上报即可补回。
2. **备份时刻之后吊销的令牌会「复活」**，备份时刻之后删除的学生会「回来」。如果恢复点之后做过吊销或删除，
   恢复后让所有人重新登录，并按审计日志重做删除：
   ```bash
   sudo -u postgres psql course -c "UPDATE tokens SET revoked = 1;"
   ```
   审计日志（`GET /admin/audit`）只恢复到备份时刻；恢复点之后的删除请以学生的申请记录为准重做。

## 预演实际跑过的结果（2026-12-08，PostgreSQL 16）

```
== 1. 起服务（production 模式）并造数据      班级视图解除抑制 / 审计已有记录
== 2. 重启服务                                令牌仍有效；名册、班级视图、审计、求助、上报都不变
== 3. 备份                                    备份文件已生成并通过自检（16K）
== 4. 模拟灾难：清空整个库                    库确实为空；旧令牌失效
== 5. 恢复                                    令牌重新有效；全部数据与灾难前一致；学生可登录
== 6. 恢复后服务仍可写                        可继续上报
共 19 项，失败 0 项
```
