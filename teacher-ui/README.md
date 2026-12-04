# 课程流水线 · 教师端（Web）

把 `tools/new_course.py` 的三阶段流水线包成浏览器里的按钮。
本服务只做“遥控器”：所有课程逻辑与质检仍在 `tools/*.py`，界面不绕过任何红线。

## 启动

```bash
pip install fastapi uvicorn python-multipart pyyaml pypdf   # 一次性
python teacher-ui/server.py                                 # 默认 http://127.0.0.1:8788
```

## 模型配置

生成类按钮（提取知识点、生成课件、作业、考卷、修订）需要模型凭证，服务按以下顺序查找：

1. 环境变量 `COURSE_GEN_BASE_URL` / `COURSE_GEN_API_KEY` / `COURSE_GEN_MODEL` / `COURSE_GEN_PROXY`
2. `teacher-ui/.env`（**不进 git**，格式见 `.env.example`）
3. `~/.codex/auth.json` 里的 `OPENAI_API_KEY`（只兜底 KEY）

## 功能地图

| 页签 | 对应流水线阶段 | 花钱吗 |
|---|---|---|
| 📚 课程总览 | 扫描主课程与 `courses/*`，预览课件/作业/考卷；课件可填写意见修订；教师确认后发布课程 | 预览/发布免费；确认修订后调一次模型 |
| 🌱 开新课 | ① 上传 PDF 或导图 = `prepare` → ② 审阅编辑候选（人工红线）→ ③ 签发 = `approve` | ① 调一次模型 |
| 🛠 生成材料 | “查看计划”只报价；“确认生成”才生成课件、作业或考卷 | 确认后按类型消耗 |

PDF 优先使用书签目录与物理页码；无书签时逐页采样，并在日志中提示教师核对覆盖范围。扫描件无文本时应先 OCR，不会直接发起无效模型调用。

任务状态保存在本机 `teacher-ui/tasks.json`（不进 git）。刷新页面后任务中心会恢复记录并续看进度；服务重启时，未完成任务会如实标记为“被中断”，不会伪报成功。

修订会先把原版备份到 `materials/_history/`，保留页面既有 `data-node-id` 节点；自检或课程校验失败会丢弃结果或回滚。

### 审核发布

“审核通过并发布”调用 `tools/publish_course.py --yes`，不消耗模型 token。系统在临时 worktree 中从 `origin/main` 建独立分支，只复制所选课程，排除 `_history` 和缓存；重建 manifest 并通过课程/页面校验后才 commit、push。不会切换教师当前分支、不会暂存无关改动，也不会直接推 `main`。

成功后界面给出预填的 GitHub PR 页面；当前未接 GitHub API，因此最后创建 PR 仍需教师点击确认。远程内容没有变化时不创建新分支或 PR。

## 安全边界

- 只监听 `127.0.0.1`，路径访问限制在仓库内（防目录穿越）
- 密钥只经环境变量传入子进程，不写盘、不进页面
- 驳回/修改的知识点以草稿 YAML 形式留痕在 `candidates/`，审核责任可追溯
- 发布必须显式确认；校验失败或 push 失败均不推 `main`，发布日志保留在任务中心
