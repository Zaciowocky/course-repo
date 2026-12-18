# CHANGELOG · course-material-generator

## 0.3.0（2026-12-18）

- 改用 `courseware-style` v0.2.0：浅蓝网格、蓝红强调、放映讲义式单页课件。
- 增加静态内容组件（内容盒、误区/修正、案例、对照、流程图、表格、KPI 等）；保持三段式页面与 `course:answer` 契约不变。
- 单页课件不使用 canvas、动画或外部资源。

## 0.2.0（2026-12-11）

- 引入 `skills/courseware-style/`：页面视觉统一为暖纸底、紫色强调的卡片式教学页。
- `tools/generate_page.py` 自动注入 `courseware-style/style-spec.md`，走工具生成即默认生效。
- 页面骨架、知识点与来源规则不变。

## 0.1.0（2026-11-27）

- 首版：综合 Skill，串起"读简报 → 规划页面 → 生成 → 练习 → 自检"全流程。
- 配套：任务单模板 `task-card.md`；页面 ID / 节点 ID / ACT 规范。
- 2026-12-02 补充：manifest 改为 `tools/build_manifest.py` 扫描生成，任务单增加 `trace` 追溯字段（Skill / 模型 / 资料版本）。
