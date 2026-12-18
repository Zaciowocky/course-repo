# 从大模型到 ChatGPT（LLM 阅读课程）

演示用的纯阅读课程：把完整的 `03_从大模型到ChatGPT.html`（132 页）原样接进来，
不重写、不重新生成课件；页面只负责“读”，个性化补充由学生端按画像懒生成并折叠。

## 结构

- `materials/chatgpt/deck.html`：完整原课件，`#pN` 直达第 N 页；课件自身的翻页、画布、交互全部保留。
- `materials/S01/pg-NNN.html`：132 个阅读包装页；iframe 指向原课件对应 slide，页面带 `data-node-id` 供补充挂载。
- `materials/manifest.yaml`：由 `tools/build_manifest.py` 扫描生成，`mode: reading`。
- `course/knowledge/knowledge_points.yaml`：14 个知识点，来源 `SRC-001`。
- `course/knowledge/sources.yaml`：来源登记。
- `course/syllabus.yaml`：`mode: reading`，132 页统一放在 S01，便于本轮演示。
- `candidates/TASK-LLM-DECK/`：教学智能体（OpenClaw `course-pipeline`，deepseek-v4-pro）
  产出的页面大纲与原始知识点/页面映射，留作溯源；不参与发布。

## 生成方式

1. 从原 HTML 机械提取 132 页逐页文本（含 canvas 上 JS 绘制的文字）；
2. 交给课程智能体提取知识点并给出逐页映射；
3. 用当前通用入口 `tools/deck_import.py` 生成包装页、课程知识库和清单，并跑
   `build_manifest.py`、`check_course.py`、`check_pages.py`；通用流程说明见 `docs/deck-import.md`。
   本课最初由 `demo/build_chatgpt_course.py` 一次性生成，该脚本仅留作历史复现。

本课程的行数检查全部为“纯阅读模式”：页面不需要 ACT，学习信号是学生点“有疑惑？展开补充”。

## 演示时学生端

- 学生打开某一页时，工作台按本机画像懒生成该页的补充，缓存在本地，默认折叠；
- 点“有疑惑？展开补充”才展开，第一次展开记 `overlay_reveal`；
- 教师端班级视图显示“阅读页展开/求助”，可根据求助展开次数和页码决定讲哪一页、改哪一页。

## 教师端本地验证

中枢启动时用 `COURSE_MCP_COURSE_ID=LLM`，并可用
`COURSE_MCP_INITIAL_CHANGELOG="首版：从大模型到 ChatGPT 完整 HTML 课件"` 覆盖默认首版说明
（默认说明还是 RAG 的）。把 `TEACHER_COURSE_ROOT` 指到 `courses/llm-chatgpt`，再起 teacher-api 与 teacher-ui。

班级视图会显示“阅读页展开/求助（少于3人也统计）”，显示每页的学生数、展开次数和浏览数；
纯阅读课程没有测验统计，因此知识点区会显示“纯阅读课程没有测验统计”。

## 学生画像 / 真实模型

真实 Hermes + DeepSeek 生成在学生机器上跑；本机可以用 `--standin` 验证链路。
`--standin` 只生成讲解，不出题（阅读模式）；真实 Hermes 的写提示在合并学生端分支后同步收紧。
