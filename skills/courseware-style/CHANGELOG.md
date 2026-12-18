# CHANGELOG · courseware-style

## 0.2.0（2026-12-18）

- 视觉改版：从放映课件样例提炼浅蓝网格、深墨蓝、蓝/红强调与黄色荧光笔；移除暖纸底和紫色主题。
- 增加 `.box`、`.prob`、`.fix`、`.case`、`.deb`、`.flow`、`.step`、`.kpi`、`table`、`.code` 等静态组件配方。
- 明确单页课件不使用 canvas、动画或额外互动；保留实验、即学即测与 `course:answer`。
- `style-spec.md` 升级为 v0.2.0，`generate_page` 的提示词注入同步生效。

## 0.1.0（2026-12-11）

- 首版：从 `courses/success-law-full/materials/S01/pg-001.html`（真实模型生成的第一页课件）提炼视觉规范。
- 固化设计令牌、页面骨架、组件配方、交互与可访问性要求。
- `tools/generate_page.py` 自动把 `style-spec.md` 注入系统提示词，后续生成默认走这套风格。
