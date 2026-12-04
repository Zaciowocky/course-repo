# 学生工作台（第 11 周原型）

任务书 2.2 / 4.5：本地网页 + FastAPI 小后端，只监听 127.0.0.1，打开本地课件，按 `data-node-id` 插入 `_overlay/` 里的补充。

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
| `--data` | `student/workbench/data` | 学生数据目录，补充存在 `_overlay/<课程>/<页面>/<OV-id>.json`；不进 git |
| `--port` | 18090 | 只监听 127.0.0.1 |

## 文件

| 文件 | 内容 |
|---|---|
| `workbench.py` | 后端：送课件（末尾加一行脚本，磁盘上的文件不变）、管补充 |
| `static/overlay.js` | 插进课件页的脚本：按白名单重建 HTML、Shadow DOM 隔离、四种预置组件 |
| `static/index.*` | 目录页 |

补充的格式与检查规则见 `contracts/overlay.schema.json`、`contracts/overlay-rules.yaml`；写入前和展示前都用 `overlay/check_overlay.py` 检查，不合格不写入、不展示。

## 还没做

- 学伴未接入，补充用 `overlay/samples/` 代替（`--demo`）
- 学习事件记录（第 12 周）、补充生成与查复用（第 13 周）、改版后自动再绑定（第 15 周；现在对不上的补充不展示）
