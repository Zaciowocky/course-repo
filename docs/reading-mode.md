# 纯阅读课程模式（reading mode）

面向“老师把已有 HTML 课件原样发布、学生先阅读、按需展开个性化补充”的课程。
它不改旧课程：旧课程仍然按每页 ACT（即学即测）和作答证据工作；只有 `mode: reading`
的课程走下面这条链路。

## 1. 课程与页面

- 在 `course/syllabus.yaml` 的 `course.mode` 写 `reading`；
- `tools/build_manifest.py` 会把模式写入 `materials/manifest.yaml` 的 `mode`；
- 页面仍保留 `<!-- pg: ... kp: ... -->`、`<body data-kp>`、`data-node-id`、知识点映射；
- **页面不需要 ACT，也不需要 `course:answer`**；
- `tools/check_pages.py` 对阅读课程跳过“每页至少一个 ACT”和“必须派发 course:answer”的检查；
- 知识点、先修链、来源仍然照旧校验。

当前示例：`tests/test_reading_mode.py` 构造了一个无 ACT 的阅读课程，并验证清单、课程检查、页面检查都通过。

## 2. 个性化补充

- 学生端每打开一页时，后台按**当前学生画像**生成这一页的补充，随后缓存在本机
  `_overlay/<course>/<page>/<OV-id>.json`；
- 生成不要求作答证据：`trigger = {reason: "reading", state: "reading", event_ids: [],
  profile: <画像快照>}`，`kind = extend_reading`；
- 生成 brief 里带当前页标题和页面正文（截断 6000 字），并明确要求**纯阅读补充、不出题**；
- 补充默认**折叠**：页面首次只显示原 HTML，页面底部出现“有疑惑？展开补充”按钮；
- 点按钮才展开；同一学生同一页已有补充时优先复用，不重复生成；
- 这是按页懒生成，不预生成全部页面；
- 原 HTML 不改，补充只存在于本机学生数据目录。

## 3. 展开当作学习信号

- 学生第一次展开某页时，工作台记一次 `op = overlay_reveal` 事件（`page_id`，自动带
  `kp_id` / 课节 / 版本）；
- **没点按钮 != 已掌握**：教师端只展示“展开次数 / 求助次数 / 浏览数”，不把它当测验分数；
- 学生报告新增可选字段 `reading.pages`：
  `[{page_id, kp_id, visits, reveals}]`；
- 课程服务按学生聚合后，在班级视图返回 `reading_pages`，教师端单独展示“阅读页展开/求助”；
- 阅读课程报告的 `kp_stats` 为空，避免把“没有作答证据”误报成未掌握。

## 4. 测试

```bash
python -m pytest tests/test_reading_mode.py -q
python -m pytest -q        # 全量
```

验证过的内容：
- 无 ACT 的阅读页能通过 `check_pages.py`；
- 没有作答证据也能得到 reading 类型的补充计划；
- 展开事件写入本机 learner.db，并进入报告 `reading`；
- 课程服务的 `reading_view` 能按学生聚合展开次数；
- 浏览器里补充默认不可见，点“有疑惑？展开补充”后可见并记录事件。

## 5. 教师改课

`tools/revise_page.py` 识别 `mode: reading` 后：
- 静态自检跳过 ACT / 即学即测 / 交互脚本要求；
- 修订提示明确“纯阅读页不要新增 ACT、即学即测、course:answer、MIS 或交互题”；
- 原有的 `data-node-id` 仍然必须全部保留，仓库级 `build_manifest + check_course` 质检照常。

## 6. 当前边界

- 真实 Hermes/DeepSeek 生成要在学生机器上跑；本机只验证了替身 tutor 的链路；
- 纯阅读模式还没有测验/掌握度；画像来自本机已有的学生画像，展开事件目前只作为教师端
  求助信号，不自动回写 BKT 掌握度；
- 完整 135 页 HTML 的课程包、教学智能体知识点映射和发布，另行准备；学生端演示分支要等
  `task/120-personal-demo` 合入 main 后再建。
