# 学生工作台

任务书 2.2 / 4.5：本地网页 + FastAPI 小后端，只监听 127.0.0.1，打开本地课件，按 `data-node-id` 插入 `_overlay/` 里的补充，把页面操作与作答记进本机 `learner.db`。

## 跑起来

```bash
cd student/workbench
pip install -r requirements.txt
python workbench.py            # http://127.0.0.1:18090
python workbench.py --demo     # 多三个演示按钮：插入样例、试插不合格的、清掉样例
```

| 选项 | 默认 | 说明 |
|---|---|---|
| `--course` | 本仓库根目录 | 课程包目录，只用其中的 `course/` 与 `materials/`，只读 |
| `--data` | `student/workbench/data` | 学生数据目录，补充存在 `_overlay/<课程>/<页面>/<OV-id>.json`，学习记录在 `learner.db`（第一次记录时才建）；不进 git |
| `--port` | 18090 | 只监听 127.0.0.1 |

## 文件

| 文件 | 内容 |
|---|---|
| `workbench.py` | 后端：送课件（末尾加两行脚本，磁盘上的文件不变）、管补充、记学习事件 |
| `static/overlay.js` | 插进课件页的脚本：按白名单重建 HTML、Shadow DOM 隔离、四种预置组件 |
| `static/events.js` | 插进课件页的第二个脚本：进页、离页、作答发给 `POST /api/events` |
| `static/index.*` | 目录页 |

补充的格式与检查规则见 `contracts/overlay.schema.json`、`contracts/overlay-rules.yaml`；写入前和展示前都用 `overlay/check_overlay.py` 检查，不合格不写入、不展示。

## 学习事件

| 页面上发生的事 | 记成 | 说明 |
|---|---|---|
| 打开课件页 | `page_enter` | 从别的页跳回看过的页，另记一条 `revisit`（刷新不算） |
| 离开课件页 | `page_leave` | `duration_s` 只算页面在前台的时间，超过 3600 按 3600 记 |
| 课件判分后派发 `course:answer` | `answer` | `item_kind=check`；答对记 `done`；误区编码不在知识库里的记 `other` |

页面只给页面 ID、活动 ID、对错、误区编码和停留秒数，知识点、课节、课程版本由后端按 `materials/manifest.yaml` 补上。写入走 `student/learner`，与本地 MCP server 共用；`learner.db` 打不开时只是记不了，课件和补充照常。

## 还没做

- 学伴未接入，补充用 `overlay/samples/` 代替（`--demo`）
- 补充里的练习题作答还不记（第 13 周与补充生成一起做）
- 补充生成与查复用（第 13 周）、改版后自动再绑定（第 15 周；现在对不上的补充不展示）
