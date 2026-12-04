# 在本地 OpenClaw 中跑通"课程生产流水线"（course-pipeline）

> 面向：已在自己电脑上部署好 OpenClaw（Docker）的队友。
> 目标：让你的 OpenClaw 里多出一个 `course-pipeline` 智能体，能调用大模型完成"提取知识点 → 生成课件"的完整流水线。
> 预计耗时：20–30 分钟。

---

## 0. 你需要准备的东西

| 项目 | 说明 |
| --- | --- |
| OpenClaw | 已用 Docker 部署（容器名一般是 `openclaw-openclaw-gateway-1`） |
| 课程仓库 | 本仓库（course-repo），先 `git clone` 或 `git pull` 到最新 |
| 中转站 API key | totokens 中转站的 key（`sk-` 开头）。找 @spongeok 要，或自己注册一个 |
| 本机代理 | Clash 等代理客户端，端口一般是 `7897`（你的可能不同，以你客户端为准）。**中转站在国内可直连的话可不要代理，先把第 3 步的代理行删掉** |

所有涉及 WSL 的路径以 Ubuntu 发行版为例；你的用户名如果不是 `sponge`，记得替换。

---

## 1. 把课程仓库同步进 OpenClaw 工作区

`course-pipeline` 智能体的工作目录必须指向一份 course-repo 副本（技能 `course-material-generator` 就在仓库的 `skills/` 里，随仓库走，不用单独装）。

```bash
# 在 WSL (Ubuntu) 里执行
mkdir -p ~/.openclaw/workspace
cp -a <你的course-repo路径> ~/.openclaw/workspace/course-repo
```

> ⚠️ 这是一份**副本**。以后仓库有更新（尤其是 `tools/` 和 `skills/`），要重新 `cp -a` 同步一次，否则智能体跑的是旧代码。

## 2. 修改 `openclaw.json`（合并，不要整个覆盖）

文件位置：`~/.openclaw/openclaw.json`。**改之前先备份**：

```bash
cp ~/.openclaw/openclaw.json ~/.openclaw/openclaw.json.bak
```

### 2.1 在 `agents.entries` 里加一项

```json
"course-pipeline": {
  "name": "课程生产流水线",
  "workspace": "/home/node/.openclaw/workspace/course-repo",
  "skills": ["course-material-generator"],
  "model": { "primary": "totokens/gpt-5.6-sol" }
}
```

> 注意 workspace 路径是**容器内视角**的 `/home/node/...`，不是 WSL 的 `/home/<你>/...`。OpenClaw 会把你的 `~/.openclaw` 挂进容器。

### 2.2 在 `models.providers` 里加 totokens 供应商

```json
"totokens": {
  "baseUrl": "https://drc.totokens.cc/v1",
  "apiKey": "在这里填你的key",
  "api": "openai-completions",
  "models": [
    {
      "id": "gpt-5.6-sol",
      "name": "GPT-5.6 Sol",
      "reasoning": false,
      "input": ["text"],
      "cost": { "input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0 },
      "contextWindow": 256000,
      "maxTokens": 16000
    }
  ]
}
```

### 2.3 在 `auth.profiles` 里加一项

```json
"totokens:default": { "provider": "totokens", "mode": "api_key" }
```

> 如果你自己的 `openclaw.json` 里已有其他智能体（比如 teaching、main），**保留它们**，只增量合并上面三块。

## 3. 修改 `.env`（追加，不是覆盖）

文件位置：OpenClaw compose 目录下的 `.env`（和 `docker-compose.yml` 同目录）。追加：

```bash
# --- course-pipeline 生成脚本 ---
COURSE_GEN_BASE_URL=https://drc.totokens.cc
COURSE_GEN_MODEL=gpt-5.6-sol
COURSE_GEN_API_KEY=在这里填你的key
COURSE_GEN_PROXY=http://host.docker.internal:7897

# 网关自身访问中转站也走本机代理（Node 24 环境代理）
HTTPS_PROXY=http://host.docker.internal:7897
HTTP_PROXY=http://host.docker.internal:7897
NODE_USE_ENV_PROXY=1
```

要点：

- `7897` 是 Clash 默认端口，**以你自己代理客户端的实际端口为准**；代理客户端要允许局域网连接（`host.docker.internal` 从容器访问宿主机）。
- 如果中转站在你的网络下**不需要代理就能访问**，删掉所有 PROXY 行。
- 前三个 `COURSE_GEN_*` 变量是给仓库里 `tools/generate_page.py`、`tools/extract_knowledge.py` 这些脚本读的，缺了脚本会直接报错。

## 4. Python 依赖：用一体化镜像（推荐）或手动安装

智能体在容器里跑脚本，需要 `python3-yaml`、`python3-jsonschema`、`python3-pytest` 三个包。

**方式 A（推荐）：构建一体化镜像，一次构建永久生效。**
本仓库 `deploy/Dockerfile.openclaw-course` 在官方镜像基础上预装了这三个包：

```bash
# 把 Dockerfile 拷到部署机，在空目录里构建（约 2 分钟）
docker build -f Dockerfile.openclaw-course -t openclaw-course:local .

# 在 openclaw 部署目录的 .env 里加一行，然后重建容器
OPENCLAW_IMAGE=openclaw-course:local
docker compose up -d
```

构建时已内置自检（三个包必须能 import，否则构建失败）。配置与课程仓库副本都在数据卷里，重建容器不会丢。

**方式 B（临时应急）：容器内手动安装。**
容器重建后包会丢，需要重装（约 3 分钟）：

```bash
docker exec -u root openclaw-openclaw-gateway-1 bash -c \
  "apt-get update && apt-get install -y python3-yaml python3-jsonschema python3-pytest"
```

> 容器名以 `docker ps` 实际显示为准。

## 5. 重启容器，让配置生效

```bash
docker compose restart   # 在 compose 目录下执行
```

## 6. 验证（三步走）

1. **智能体在线**：通过 OpenClaw 的聊天渠道（Web 控制台或企微）对 `course-pipeline` 发一句"你好，介绍一下你自己"，能正常回复即配置生效。
2. **脚本可用**：在容器里跑一次校验，应当输出校验通过：

   ```bash
   docker exec openclaw-openclaw-gateway-1 bash -c \
     "cd /home/node/.openclaw/workspace/course-repo && python3 tools/check_course.py"
   ```

3. **模型链路通**：让 `course-pipeline` 生成一页测试课件（或对脚本做一次小规模调用）。如果返回 503，等 20 秒重试即可（中转站偶发，属正常现象）。

## 7. 常见问题

| 症状 | 原因与解法 |
| --- | --- |
| 脚本报 `COURSE_GEN_API_KEY 未设置` | 第 3 步的 `.env` 没生效，确认追加后重启了容器 |
| 调用超时 / 连接被拒 | 代理端口不对，或代理客户端没开"允许局域网连接"；或你的网络本可直连，删掉 PROXY 行 |
| 503 Service Unavailable | 中转站偶发抖动，等 20 秒重试 |
| 容器重建后脚本报缺包 | 用了方式 B 手动装包且容器重建了；改用方式 A 的一体化镜像即可根治 |
| 智能体看不到最新的工具/技能 | 仓库副本没同步，重做第 1 步 |

---

有问题找 @spongeok（本配置 2026-12-04 在其机器上实测通过）。
