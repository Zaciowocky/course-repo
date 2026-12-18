# 从教材生成放映 deck（第 2 项）

前四个阶段完全沿用现有开新课流水线：`prepare → approve → outline → approve-outline`。差别只在最后一步：

- 原先是 `new_course.py generate` 按课节逐页生成 HTML；
- 现在用 `new_course.py generate-deck` 按大纲里的每个知识点调用模型，生成若干张幻灯片，套进统一模板，并用 `S.push` 登记。

教师端已接入：在“生成材料”页底部有“放映课件（整门课）”卡片，选择课程后先“查看计划与估算”，确认后才调用 `generate-deck --yes`。命令行入口仍然保留。生成结果写回**已经通过审核大纲的课程目录**，知识点和大纲内容不变，只替换材料。

## 命令

```bash
# 前四步照旧（示例）
python tools/new_course.py outline --root courses/<课程> \
  --task-dir candidates/TASK-xxx --audience "学生画像" --sessions 1 --minutes 45 --target-kps 12
python tools/new_course.py approve-outline --root courses/<课程> --task-dir candidates/TASK-xxx

# 第 5 步改为生成放映课程；不加 --yes 只打印计划，不调模型
python tools/new_course.py generate-deck \
  --root courses/<课程> \
  --slides-per-kp 2 \
  --yes
```

模型配置沿用 `COURSE_GEN_*`（见 `tools/generate_page.py` 顶部说明）；缺少 `COURSE_GEN_API_KEY` 时直接报错，不会使用替身。

- `--slides-per-kp`：每个知识点生成几张幻灯片，默认 2。
- `--attempts`：同一知识点输出自检失败时最多请求多少次，默认 2。
- `--replace`：替换已有页面或旧 deck；旧文件备份到 `materials/_history/deck-gen-*`。首次生成不用加。
- `--yes`：确认调用模型；没有它进入只读计划模式。

也可以直接运行 `python tools/generate_deck.py --root ... --yes`。

## 生成结果

- `materials/deck/deck.html`：生成的 deck；`P` 是课节标题，`S.push({p: 课节下标, h: 幻灯片 HTML})` 逐张登记；
- `materials/<Sxx>/pg-NNN.html`：每个幻灯片一个阅读外壳页，`data-kp` 自动对应该知识点（每页只挂一个知识点）；
- 课节内页号从 1 重新开始；如果大纲有多个课节，会生成多课节的外壳页；
- `materials/manifest.yaml`：由 `tools/build_manifest.py` 重建；
- `materials/deck/_gen/mapping.yaml`：slide/页面/课节/知识点的自动映射留痕；
- `course/syllabus.yaml` 的 `course.mode` 改为 `reading`（放映课不要求 ACT）。

生成后自动运行 `build_manifest`、`check_course`、`check_pages`，并检查 deck 能被现有的 s-push-v1 识别器识别。任何一步失败都会删除新产物并恢复旧材料/旧大纲；如果用了 `--replace`，旧文件保留在 `_history` 里。

## 设计约束

- 幻灯片由 `tools/deck_slide_skeleton.md` 约束为单张 HTML 片段，由模板 `tools/templates/deck.html` 包装；
- 模板复用现有 deck 的播放器、进度条、`#pN` deep link、`deck-page` 消息和键盘翻页；
- 模型只产出静态 HTML（不使用 script、iframe、img、外部资源或事件处理属性）；
- 每课节的模型提示按大纲中的 `knowledge_points` 逐个生成，知识点直接来自已审核知识库，不再重新抽取；
- 自动映射的来源是“幻灯片生成时所属的知识点”，不需要再跑一次页面映射 agent。

## 当前限制

- 这是纯阅读/放映课件，不生成 ACT 测验页；
- 生成按整门课程一次性完成，还没有做“只生成某个课节”或断点续生成；
- 幻灯片为静态 HTML；样例中的 canvas 图示、交互控件和动画不复刻；
- 教师端已提供“放映课件（整门课）”卡片，仍需先经过前四步并签发大纲。
