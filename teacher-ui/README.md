# 课程流水线 · 教师端（Web）

把 `tools/new_course.py` 的三阶段流水线包成浏览器里的按钮。
本服务只做"遥控器"：所有课程逻辑与质检仍在 `tools/*.py`，界面不绕过任何红线。

## 启动

```bash
pip install fastapi uvicorn python-multipart pyyaml   # 一次性
python teacher-ui/server.py                            # 默认 http://127.0.0.1:8788
```

## 模型配置

生成类按钮（提取知识点、生成课件）需要模型凭证，服务按以下顺序查找：

1. 环境变量 `COURSE_GEN_BASE_URL` / `COURSE_GEN_API_KEY` / `COURSE_GEN_MODEL` / `COURSE_GEN_PROXY`
2. `teacher-ui/.env`（**不进 git**，格式见 `.env.example`）
3. `~/.codex/auth.json` 里的 `OPENAI_API_KEY`（只兜底 KEY）

## 功能地图

| 页签 | 对应流水线阶段 | 花钱吗 |
|---|---|---|
| 📚 课程总览 | 只读扫描 `courses/*` + 主课程，点击页签内嵌预览课件 | 否 |
| 🌱 开新课 | ① 上传导图 = `prepare` → ② 审阅编辑候选（人工红线）→ ③ 签发 = `approve` | ① 调一次模型 |
| 🛠 生成课件 | "查看计划" = `generate`（无 --yes，只报价）；"确认生成"才 `--yes` | 确认后按页消耗 |

## 安全边界

- 只监听 `127.0.0.1`，路径访问限制在仓库内（防目录穿越）
- 密钥只经环境变量传入子进程，不写盘、不进页面
- 驳回/修改的知识点以草稿 YAML 形式留痕在 `candidates/`，审核责任可追溯
