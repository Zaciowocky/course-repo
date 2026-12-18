# 课程 MCP 服务

教师端与学伴调用的课程服务：发课程版本、收学习上报、出班级视图。

- 账号由教师导入花名册建立，学生用「学号 + 初始密码」登录，首次登录必须改密
- 上报报文直接按 `contracts/report.schema.json` 校验，服务端不重复定义字段
- 数据落 SQLite（单文件），换 PostgreSQL 只需要换仓储实现，见文末

## 跑起来

```bash
cd services/course-mcp
pip install -r requirements.txt
uvicorn app:app --reload --port 8000
# http://127.0.0.1:8000/docs
```

首次启动若库里没有任何账号，会用环境变量创建一个开发用教师账号并打印出来：

```
[dev] 已创建教师账号 teacher / Teacher@12345，首次登录需改密
```

> 这是开发便利。真实部署必须改掉，并且保留「首次登录改密」的强制。

## 账号流程

```
教师导入花名册  →  系统按学号建账号，生成初始密码（只返回一次）
        ↓
学生用 学号 + 初始密码 登录  →  拿到 token，但 must_change_password = true
        ↓
调用业务接口一律 403（AUTH-403-05），只能先改密
        ↓
改密成功后正常使用
```

**教师登录**

```bash
curl -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"teacher","password":"Teacher@12345"}'
```

**导入花名册（CSV）**

```bash
curl -X POST "http://127.0.0.1:8000/admin/roster/csv" \
  -H "Authorization: Bearer <教师token>" \
  -H "Content-Type: text/csv" \
  --data-binary @roster.sample.csv
```

表头支持 `学号,姓名,班级` 或 `student_id,name,class_name`，UTF-8 带 BOM 也能读（Excel 导出的默认格式）。

返回：

```json
{
  "created": [
    {"student_id": "2026101", "username": "2026101", "name": "张三", "initial_password": "k7m2xq9r"}
  ],
  "reset": [],
  "skipped": [],
  "note": "初始密码只在此处返回一次，请导出后发给学生；学生首次登录必须改密。"
}
```

重复导入默认跳过已有学号；加 `?reset_existing=true` 会重置密码（同样只返回一次）。

**学生改密**

```bash
curl -X POST http://127.0.0.1:8000/auth/password \
  -H "Authorization: Bearer <学生token>" \
  -H "Content-Type: application/json" \
  -d '{"old_password":"k7m2xq9r","new_password":"MyPass2026"}'
```

## 接口

| 接口 | 谁可调用 | 说明 |
|---|---|---|
| `POST /auth/login` | 所有人 | 用户名 + 密码换 token |
| `POST /auth/password` | 已登录 | 改密，首次登录必须调用一次 |
| `POST /auth/revoke` | 已登录 | 吊销自己的 token |
| `POST /admin/roster` | 教师 | 导入花名册（JSON） |
| `POST /admin/roster/csv` | 教师 | 导入花名册（CSV 原文） |
| `GET /admin/roster` | 教师 | 花名册与登录状态 |
| `GET /tools/get_course_version` | 学生、教师 | tag、变更说明、上报格式版本 |
| `POST /tools/report_progress` | 学生 | 按 report.v0.2 校验、去重、版本闸 |
| `GET /tools/get_announcements` | 学生、教师 | 公告 |
| `POST /tools/report_issue` | 学生 | 学生求助，教师可在 list_issues 看到 |
| `GET /tools/get_class_view` | 教师 | 班级视图，含四类标记与小样本抑制 |
| `GET /tools/list_issues` | 教师 | 待处理的学生问题 |
| `GET /healthz` `GET /readyz` | 公开 | 探活 / 就绪（含数据库与契约检查） |

## MCP 接入

服务同时提供一个 MCP 传输端点：`POST /mcp`，JSON-RPC 2.0，鉴权与 REST 相同（同一个 Bearer token）。
工具逻辑与 REST 完全共用，不存在两套实现。

```bash
# 1. 初始化
curl -X POST http://127.0.0.1:8000/mcp \
  -H "Authorization: Bearer <token>" -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize"}'

# 2. 列出可用工具（按角色过滤）
curl -X POST http://127.0.0.1:8000/mcp \
  -H "Authorization: Bearer <token>" -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":2,"method":"tools/list"}'

# 3. 调用工具
curl -X POST http://127.0.0.1:8000/mcp \
  -H "Authorization: Bearer <token>" -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"get_course_version","arguments":{}}}'
```

已支持的方法：`initialize`、`tools/list`、`tools/call`、`ping`，以及 `notifications/*`（返回 202）。

**工具按角色过滤**：

| 角色 | 可见工具 |
|---|---|
| 学生 | `get_course_version`、`get_announcements`、`report_progress`、`report_issue` |
| 教师 | `get_course_version`、`get_announcements`、`get_class_view`、`list_issues`、`import_roster`、`list_roster` |

**错误分两层**：

- 协议级错误走 JSON-RPC 的 `error`（`-32601` 方法不存在、`-32602` 工具不存在、`-32001` 越权）
- 工具执行错误放进 `result.content` 并置 `isError: true`，方便模型读到原因后自行纠正，例如多带字段被 schema 拒：

```json
{"result": {"content": [{"type": "text", "text": "{\"error\": \"DATA-422-01 <root>: Additional properties are not allowed ('question_text' was unexpected)\"}"}], "isError": true}}
```

> 这是最小可用的传输层：单次 POST 调用，不维持 SSE 会话。要用标准 MCP 客户端（如 MCP Inspector）连，需要补会话管理，属于后续工作。

## 发布、公告与求助回复（中枢 → 学生）

| 接口 | 谁 | 作用 |
|---|---|---|
| `POST /admin/course/versions` | 教师 | 发布新版课件 `{tag, changelog, migration_required?, announce?}`，默认同时发公告 |
| `GET /tools/list_course_versions` | 都可 | 已发布的全部版本，从旧到新 |
| `POST /admin/announcements` | 教师 | 发公告 `{title, body, tag?}` |
| `POST /admin/issues/{issue_id}` | 教师 | 回复并 / 或关闭求助 `{reply?, status?}`，`status` 默认 `resolved` |
| `GET /me/issues` | 学生 | 自己的求助、状态与教师回复 |

**版本闸**：上报的 `course_version` 必须在 `get_course_version` 返回的 `accepted_versions` 里——
最近一次「要求迁移」的版本及其之后的所有版本。发小修版（`migration_required=false`）时，
还没刷新课件的学生照样能上报；发了要求迁移的版本，旧版上报返回 `DATA-422-03` 并提示当前版本。

库里没有任何版本时（全新库或被清空）自动登记首版 `v0.1.0`。

## 数据导出与删除（隐私）

学生对自己的数据有完整处置权，教师可代为导出或删除：

| 接口 | 谁 | 作用 |
|---|---|---|
| `GET /me/export` | 学生 | 导出自己的账号信息、全部上报原文、求助记录 |
| `POST /me/delete-data` | 学生 | 只删学习数据，账号保留（「清空我的学习记录」） |
| `DELETE /me` | 学生 | 连账号一起删，令牌立即失效 |
| `GET /admin/students/{学号}/export` | 教师 | 代学生导出 |
| `DELETE /admin/students/{学号}` | 教师 | 代学生删除（只对学生账号生效，教师账号返回 404） |

删除是**真删**，不是标记：`reports`、`kp_stats`、`misconceptions`、`content_gaps`、`issues` 逐表清掉，
班级视图随之少一个人（有测试锁住）。

每次删除、导出都会写一条审计记录，见下一节。

## 审计日志

`audit_log` 表记录「谁、什么时候、对谁、做了什么」，教师用 `GET /admin/audit` 查（按时间倒序，
可用 `action`、`target`、`limit` 过滤，`limit` 最大 500）。

| action | 什么时候写 | target | detail |
|---|---|---|---|
| `auth.password_change` | 改密成功（含首次改初始密码） | 用户名 | `was_initial` |
| `auth.revoke` | 吊销令牌 | 用户名 | — |
| `roster.import` | 导入花名册（JSON/CSV/MCP） | — | 新建/跳过/重置人数，被重置的学号 |
| `student.delete_data` | 学生清空学习数据 | 学号 | 各表删除行数 |
| `student.delete_account` | 学生注销账号 | 学号 | 各表删除行数、账号是否删除 |
| `admin.export_student` | 教师导出某学生数据 | 学号 | 上报条数、求助条数 |
| `admin.delete_student` | 教师删除学生 | 学号 | 各表删除行数 |

约定：

- **只记动作、对象与计数**，不记密码（包括一次性初始密码）、上报内容或求助原文，有测试锁住。
- **失败的动作不记**（原密码错、删除不存在的学生），记录里只有真正发生过的事。
- **学生删数据不清审计**：审计本身就是为了证明「删过」，学号作为对象保留。
- 审计 ID 形如 `AUD-<纳秒时间戳>-<随机>`，SQLite 与 PostgreSQL 都按它排序，同一秒内也保持先后。

## 安全设计

| 项 | 做法 |
|---|---|
| 密码 | PBKDF2-HMAC-SHA256，12 万轮，每人独立盐 |
| 初始密码 | 8 位随机，去掉易混字符，只在导入响应里出现一次 |
| 令牌 | 库里只存 SHA-256 哈希，明文只在登录响应里出现 |
| 首次登录 | 强制改密，未改密时业务接口一律 403 |
| 隐私 | 上报报文里没有自由文本字段，多一个字段直接被 schema 拒 |
| 教师账号保护 | 花名册学号与教师用户名重名时一律跳过（即使带 `reset_existing`）；`DELETE /admin/students/*` 只删学生 |
| 越权矩阵 | `tests/test_authz_matrix.py`：每个接口 × 每种身份 + 同班互查 + 令牌失效，新增接口往表里加一行 |

## 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `COURSE_MCP_DB` | `services/course-mcp/course-mcp.db` | SQLite 文件路径 |
| `COURSE_MCP_TOKEN_TTL_HOURS` | `168` | 令牌有效期（小时） |
| `COURSE_MCP_ADMIN_USER` | `teacher` | 种子教师账号 |
| `COURSE_MCP_ADMIN_PASSWORD` | `Teacher@12345` | 种子教师密码，部署时必改 |
| `COURSE_MCP_ENV` | `development` | 设为 `production` 时启动前自检：必须用 PostgreSQL、种子教师密码不能是默认值且 ≥12 位 |
| `COURSE_MCP_MIN_SAMPLE` | `5` | 班级视图知识点统计的小样本阈值；默认 5，演示时可设 2（要重启中枢） |

## 班级视图的口径

- 每名学生、每个知识点只取 **`period.to` 最大、同日期后到的一条**（SQL 窗口函数，不靠插入顺序）
- 上报人数 < `min_sample` 的知识点返回 `suppressed: true`，不给任何数字；`min_sample` 默认 5，可由 `COURSE_MCP_MIN_SAMPLE` 设置
- 四类标记：

| 标记 | 条件 |
|---|---|
| `unmastered_high` | 未掌握（unseen + gap）比例 ≥ 0.6 |
| `hint_dependent` | 提示后正确率 − 独立正确率 ≥ 0.25 |
| `misconception_common` | 同一误区编码出现在 ≥ 30% 的学生身上 |
| —— | 同一页面被 ≥ 3 名学生报内容缺口时列在 `content_gaps` |

阈值在 `app.py` 顶部通过 `COURSE_MCP_MIN_SAMPLE` 配置（默认 5）；教师端班级页的提示读取接口返回的 `min_sample`。

## 换成 PostgreSQL

**两个后端都已验证**：同一套仓储断言在 SQLite 与 PostgreSQL 上各跑一遍
（`tests/test_store_contract.py`，CI 里有独立 job 带 postgres 服务容器）。

切换只靠一个环境变量，不需要改代码：

```bash
# 起一个本地 PostgreSQL
docker run -d --name course-pg \
  -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=course \
  -p 55432:5432 postgres:16-alpine

# 用 PostgreSQL 启动服务
export COURSE_MCP_DSN="postgresql://postgres:postgres@127.0.0.1:55432/course"
uvicorn app:app --port 8000
```

不设 `COURSE_MCP_DSN` 就用 SQLite（本地开发与单元测试的默认）。

```bash
# 两个后端一起验证
COURSE_MCP_PG_DSN="postgresql://postgres:postgres@127.0.0.1:55432/course" \
  python -m pytest tests/test_store_contract.py -v
```

实现细节：

- 驱动用纯 Python 的 `pg8000`，不碰编译型依赖（Windows + Python 3.14 友好）
- 去重靠 `ON CONFLICT (report_id) DO NOTHING`，不靠捕获异常
- 「每生每知识点最新一条」两边都用窗口函数，行为一致
- 表结构 `store/schema.sql` 两库通用；时间存 ISO 8601 文本，字符串序即时间序

## 测试

```bash
cd services/course-mcp
python -m pytest -q
```

74 条（带 PostgreSQL 再加 8 条），覆盖：花名册导入（JSON/CSV/BOM/表头错误）、登录与改密、首次登录拦截、越权矩阵、报文校验、去重、班级视图聚合与抑制、MCP 传输、导出与删除、审计日志。

## 部署

学校服务器上的安装、HTTPS、备份与恢复见 [`deploy/course-mcp/README.md`](../../deploy/course-mcp/README.md)，上线前先跑其中的预演脚本。
