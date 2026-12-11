# 学生端模拟 → 教师处理：交接说明

目标：学生端同学用 `success-law-full` 的 S02 多知识点课件模拟一个班，把班级视图 / 求助交给教师；教师回答或改课件。

## 1. 获取课程

等 `feat/2-teaching-loop → main` 的 PR 合并后：

```bash
git clone git@github.com:Zaciowocky/course-repo.git
cd course-repo
```

课程在 `courses/success-law-full/`（S01 六页 + S02 两页，多知识点页在 S02）。

## 2. 起这门课的中枢

```bash
cd services/course-mcp
COURSE_MCP_COURSE_ID=SUC \
COURSE_MCP_DB=$PWD/suc-hub.db \
COURSE_MCP_ADMIN_PASSWORD='Teacher@12345' \
python -m uvicorn app:app --host 0.0.0.0 --port 8010
```

> `COURSE_MCP_COURSE_ID` 是新加的环境变量；不设时仍是 RAG。

## 3. 灌一个模拟班（6 人）

另开终端，在仓库根目录：

```bash
python demo/seed_course.py \
  --hub http://127.0.0.1:8010 \
  --course courses/success-law-full \
  --course-id SUC --session S02
```

会创建 6 名学生、写入 S02 的学习事件和 3 条求助，并打印班级视图摘要。

## 4. 起学生工作台

```bash
python student/workbench/workbench.py \
  --course courses/success-law-full \
  --hub http://127.0.0.1:8010 \
  --port 18091
```

浏览器打开 `http://127.0.0.1:18091`，用模拟学生登录（初始密码见 seed 输出；seed 后统一为 `Student@2026`），进入 S02 页面作答。

## 5. 交给教师的两样东西

### 方式 A：JSON 快照（最简单）

用教师账号取两份 JSON：

```bash
TOKEN=$(curl -s -X POST http://127.0.0.1:8010/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"teacher","password":"Teacher@12345"}' | python -c 'import json,sys;print(json.load(sys.stdin)["token"])')

curl -s -H "Authorization: Bearer $TOKEN" \
  'http://127.0.0.1:8010/tools/get_class_view?course_id=SUC' > class-view.json

curl -s -H "Authorization: Bearer $TOKEN" \
  'http://127.0.0.1:8010/tools/list_issues?course_id=SUC' > issues.json
```

把 `class-view.json`、`issues.json` 发给教师。

也可以一键导出：

```bash
python demo/export_class.py --hub http://127.0.0.1:8010 \
  --course-id SUC --out tmp/suc-export
```

会生成 `class-view.json`、`issues.json`、`summary.txt`。

### 方式 B：直接发中枢数据库

把 `services/course-mcp/suc-hub.db` 发给教师；教师用同一门课起中枢即可看到完整班级视图和求助。

## 6. 教师侧

教师为 SUC 另起一个 teacher-api（不要用 RAG 那个）：

```bash
COURSE_MCP_URL=http://127.0.0.1:8010 \
COURSE_MCP_COURSE_ID=SUC \
TEACHER_COURSE_ROOT=$PWD/courses/success-law-full \
TEACHER_API_DB=$PWD/tmp/suc-approvals.db \
TEACHER_API_TOKEN=<教师 API token> \
python services/teacher-api/server.py --port 8793
```

再起教师端：

```bash
COURSE_MCP_URL=http://127.0.0.1:8010 \
COURSE_MCP_COURSE_ID=SUC \
TEACHER_API_BASE=http://127.0.0.1:8793 \
TEACHER_UI_PORT=8792 \
TEACHER_UI_PASSWORD='<教师密码>' \
python teacher-ui/server.py
```

打开 `http://127.0.0.1:8792/?course=SUC#class`，即可看到：

- 班级视图：`KP-SUC-192` 未掌握 60%、共性误区 `MIS-SUC-192-01`；
- 学生求助：3 条，可直接回复；
- 改课件：按改课审批流程改页 → 发布新版本。

教师回答或改完后，把更新后的课件/中枢数据库发回学生端即可。
