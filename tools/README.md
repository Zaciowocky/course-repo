# 工具

| 脚本 | 用途 |
|---|---|
| `check_course.py` | 课程结构校验，CI 与本地共用 |
| `build_manifest.py` | 扫描 materials/ 反向生成 manifest.yaml，防止页面与清单漂移 |
| `extract_knowledge_full.py` | PDF/思维导图全文分批，细粒度、不限数量提取候选知识点与覆盖表 |
| `approve_knowledge.py` | 教师第一次签发后入库完整知识点，不机械排课 |
| `generate_outline.py` | 根据授课对象、课时和约 30 个知识点的规划目标生成大纲候选 |
| `approve_outline.py` | 教师第二次签发后分配 session/core；校验失败恢复原文件 |
| `new_course.py` | 五阶段开新课总控：prepare → approve → outline → approve-outline → generate / generate-deck |
| `make_prompt.py` | 由任务单 + 知识库 + 骨架规范组装课件生成简报 |
| `generate_page.py` | 调模型 API 按简报生成课件页面，静态自检 + 仓库质检通过才落盘 |
| `page_skeleton.md` | 课件页面骨架规范（生成器的格式硬约束，提炼自现有 8 页） |
| `watch_sources.py` | 来源监测（手动触发）：检查动态来源是否有新版本，输出候选更新清单；只提建议不改课程 |
| `weekly_report_demo.py` | 班级周报样例生成器：模拟数据灌入 course-mcp 后调 get_class_view，渲染周报 Markdown 并映射到课件页面 |
| （后续）`build.py` | 由 materials/ 生成可分发课程包 |
| `publish_course.py` | 教师审核后在隔离 worktree 校验单门课程，提交并 push 独立发布分支，返回 PR 链接；可选登记中枢版本 |
| `hub_client.py` | 课程中枢教师端客户端（花名册、班级视图、求助回复、版本发布），只用标准库 |
| `deck_course.py` | 放映 deck 的识别与单张 slide 读取/替换（教师端修订共用） |
| `deck_outline.py` | 从 s-push-v1 deck 抽每页标题/文字；有 Playwright 时含画布 fillText 文字 |
| `deck_import.py` | 已有 HTML deck 导入的命令行总控：prepare → extract → review → build → publish，不新增 UI |
| `generate_deck.py` | 已审核大纲 → 按知识点调用模型生成 deck 幻灯片、包装页与自动映射，写回课程；教师端“生成材料”页提供整门课卡片 |
| `templates/deck.html` | 生成 deck 的 s-push-v1 模板（播放器、进度条、#pN、学生端消息） |
| `deck_slide_skeleton.md` | 生成幻灯片的模型骨架规范（JSON 输出、可用 class、内容约束） |

## 课程审核发布

```bash
python tools/publish_course.py --root .                 # 只展示主课程发布计划，不动 Git
python tools/publish_course.py --root . --yes           # 校验、commit、push 主课程
python tools/publish_course.py --root courses/demo --yes # 只发布 courses/demo
python tools/publish_course.py --root . --yes --hub http://127.0.0.1:8000 \
  --publish-version --tag v0.2.1                        # push 后登记中枢版本
```

发布只复制所选课程，排除 `_history`；不会夹带当前工作区的其他改动或直接推 main。
成功输出 `PR_URL=<预填 compare URL>`；登记中枢成功时再输出 `HUB_VERSION=<tag>`。
中枢不可达只告警，不回滚已完成的 Git 发布。测试使用本地 bare 远程，不访问 GitHub。

## 开新课：完整总库 → 课程子集

```bash
# 1. 只生成全文分批计划和报价，不调模型
python tools/new_course.py prepare --source 教材.pdf --course-name 课程暂名 --kp-prefix SUC --dry-run

# 2. 教师审核覆盖表和知识点后入库；此时 sessions 仍为空
python tools/new_course.py approve --root courses/<课程目录> --task-dir candidates/TASK-XXX \
  --course-id SUC --course-name 正式课程名 --src-title 教材名

# 3. 按授课对象生成大纲候选；--target-kps 是软目标，未选知识点保留
python tools/new_course.py outline --root courses/<课程目录> --task-dir candidates/TASK-XXX \
  --audience "大一零基础学生" --sessions 10 --minutes 45 --target-kps 30 --dry-run

# 4. 教师第二次签发，才正式写 syllabus 和 session/core
python tools/new_course.py approve-outline --root courses/<课程目录> --task-dir candidates/TASK-XXX

# 5. 按课节知识子集生成；无 --yes 只报价
python tools/new_course.py generate --root courses/<课程目录> --session S01
```

prepare、outline 的 `--dry-run` 绝不调用模型。真实提取中断后加 `--resume` 复用已完成批次。
两道人工审核分别负责“知识完整正确”和“课程选择及顺序”；自动覆盖表不能代替教师签发。

## 课件生成流水线（任务单 → 页面）

```bash
python tools/make_prompt.py --task task.yaml --out brief.md   # 1. 组装生成简报
export COURSE_GEN_BASE_URL=...   # OpenAI 兼容地址（官方/中转站均可）
export COURSE_GEN_API_KEY=...    # 只走环境变量，永不进 git
export COURSE_GEN_MODEL=...      # 如 deepseek-chat / gpt-6-astra
export COURSE_GEN_PROXY=...      # 可选，如 http://127.0.0.1:7897
python tools/generate_page.py --brief brief.md                # 2. 生成 + 质检落盘
python tools/generate_page.py --brief brief.md --dry-run      #   只演练不入库
```

安全线：缺来源的知识点直接停工；key 只读环境变量；静态自检（骨架规范、节点撞号、
外部依赖禁令）或仓库级质检（build_manifest + check_course）不过 → 产出自动删除。
每次生成输出留痕记录（模型、用量、简报哈希），贴进 PR 描述即可。

## 来源监测用法

```bash
python tools/watch_sources.py             # 联网检查，并把指纹写入监测基线
python tools/watch_sources.py --dry-run   # 只出报告，不更新基线
python tools/watch_sources.py --offline   # 不联网，只列出监测范围（CI/演示用）
```

监测基线保存在 `course/knowledge/source-watch-state.json`（入库共享，团队共用同一份“上次见到”的状态）。
脚本只输出候选清单，任何课程改动都需教师审核后另行提交 PR。定时版（第 15 周）在此基础上加 cron 触发即可。

## 班级周报样例

```bash
python tools/weekly_report_demo.py            # 生成 docs/weekly-report-sample.md
python tools/weekly_report_demo.py --out 任意路径.md
```

脚本在临时数据库里灌入 8 名模拟学生的 report.v0.2 报文（含触发三类标记、内容缺口、
小样本抑制的设定），只写周报文档，不改课程文件。
