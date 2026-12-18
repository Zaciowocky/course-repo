# 导入已有 HTML deck（命令行，不新增 UI）

适用：老师手里已经有一份按 `s-push-v1` 写好的完整 `deck.html`，需要变成一门纯阅读/放映课程。

本次不新增教师端页面或一级页签；整条流程在命令行里完成，教师端原有发布流程可以继续使用。工具入口是
`tools/deck_import.py`，共五个阶段：

1. **prepare**：保存 deck，逐页抽文字（有 Playwright 时用浏览器翻页，并采集 canvas `fillText` 的文字；否则静态解析）。
2. **extract**：调用 OpenClaw `course-pipeline`，按要求产出知识点和“每页 → 知识点”映射；也支持 `--mapping` 直接接收人工映射。
3. **review**：生成 `review.md`；教师审核候选目录里的 `mapping.yaml`。
4. **build**：必须加 `--confirm-reviewed`，生成阅读外壳、知识库、大纲和清单，并跑 `build_manifest`、`check_course`、`check_pages`。
5. **publish**：复用 `tools/publish_course.py` 发布。

## 命令

```bash
# 1. 上传 deck、抽文字；候选目录自己选，建议放 candidates/ 下
python tools/deck_import.py prepare \
  --deck path/to/deck.html \
  --task candidates/deck-LLM-20261218 \
  --course-id LLM \
  --course-title "从大模型到 ChatGPT"

# 2. 请 OpenClaw course-pipeline 生成知识点与页面映射
python tools/deck_import.py extract --task candidates/deck-LLM-20261218

# 或者：已经有映射，直接接收（会做结构检查并生成审核表）
python tools/deck_import.py extract --task candidates/deck-LLM-20261218 \
  --mapping path/to/mapping.yaml

# 3. 看审核表、按需改 mapping.yaml
python tools/deck_import.py review --task candidates/deck-LLM-20261218

# 4. 教师确认审核通过后再构建（必须显式确认）
python tools/deck_import.py build \
  --task candidates/deck-LLM-20261218 \
  --out courses/llm-chatgpt \
  --confirm-reviewed

# 5. 发布；--hub 可选，只有登记中枢版本时才传
python tools/deck_import.py publish --out courses/llm-chatgpt \
  --hub http://127.0.0.1:8000 --course-id LLM --tag v0.2.0
```

`prepare` 默认用浏览器抽文字；没有 Playwright 或浏览器起不来时会打印原因并改用静态解析。需要显式跳过浏览器可加 `--static-text`。
构建前会检查 `page_map` 是否覆盖 1..N、知识点 ID/必填字段/难度是否合法，schema 外的字段（例如 `source_pages`）会被剔除。

## OpenClaw 连接

`extract` 默认通过本机 Docker 里的 OpenClaw 调用 `course-pipeline`，可用环境变量覆盖：

| 环境变量 | 默认值 | 说明 |
|---|---|---|
| `OPENCLAW_CONTAINER` | `openclaw-openclaw-gateway-1` | OpenClaw 容器名 |
| `OPENCLAW_AGENT` | `course-pipeline` | 教学智能体 id |
| `OPENCLAW_WORKSPACE` | `/home/node/.openclaw/workspace/course-repo` | 容器内课程仓库工作区；任务文件会复制到其 `deck-import/<task>` 下 |
| `OPENCLAW_TIMEOUT` | `900` | 等待 agent 的秒数 |

调用前会先把 `outline.txt` 和 `prompt.md` 复制进 OpenClaw 工作区；agent 写完 `mapping.yaml` 后取回候选目录。
如果 Docker/OpenClaw 或模型端点不可用，`extract` 会报错并留下 `agent.log`；可以改用 `--mapping` 传入人工映射，再继续 `review`/`build`。

## 产物

候选目录：

- `deck.html`：原 deck 副本
- `outline.json` / `outline.txt`：每页标题和文字
- `meta.json`：课程 id、标题、课节、页数
- `mapping.yaml`：知识点与页面映射（教师可编辑）
- `review.md`：审核表
- `prompt.md` / `agent.log`：agent 调用留痕

构建后课程目录里没有 ACT/测验页；每页是外壳页，iframe 指向同一份 `materials/deck/deck.html#pN`。
生成后会用 deck 识别器复核页数与 slide 数量，避免出现“外壳有了但 deck 对不上”。
