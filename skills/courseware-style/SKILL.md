---
name: courseware-style
description: 课件页统一视觉风格（浅蓝网格、蓝红强调、静态放映讲义组件）。生成 HTML 课件时必须遵循；tools/generate_page.py 会自动把它注入系统提示词。
version: 0.2.0
license: Apache-2.0
metadata:
  owner: spongeok
  contracts: [tools/page_skeleton.md]
  applied_by: tools/generate_page.py
  style_spec: skills/courseware-style/style-spec.md
---

# 课件页视觉风格

## 什么时候用

任何需要生成/重写 HTML 课件页的时候。它只规定“长什么样、怎么排版、用什么静态组件”，不改变页面骨架、知识点与来源规则（那些在 `tools/page_skeleton.md` 和 `course-material-generator` 里）。

## 风格关键词

浅蓝方格纸底、深墨蓝正文、蓝色主强调、红色纠错、黄色荧光笔；扁平白/浅蓝内容盒、清晰的对比排版、放映讲义感、无重圆角、无重阴影、无外部资源、无 canvas/动画。

## 设计令牌

| 变量 | 值 | 用途 |
|---|---|---|
| `--paper` / `--paper-2` | `#E7ECF3` / `#F4F7FA` | 方格纸底、浅色卡片 |
| `--ink` / `--ink-2` / `--ink-3` | `#152438` / `#41556F` / `#7488A1` | 主正文 / 次正文 / 辅助信息 |
| `--blue` / `--blue-soft` | `#1D5FC4` / `#D6E3F8` | 主强调、选中态、强调卡片 |
| `--red` / `--red-soft` | `#C4342A` / `#F7DDDA` | 纠错、反例、错误反馈 |
| `--mark` | `#FFE486` | 荧光笔重点 |
| `--green` / `--amber` | `#1F7A5C` / `#B5761A` | 正确反馈 / 提示条 |
| `--line` | `#BFCAD9` | 边框与分隔线 |

字体：`"PingFang SC", "Hiragino Sans GB", "Source Han Sans SC", "Noto Sans CJK SC", "Microsoft YaHei", system-ui, sans-serif`，行高 1.7；数学/页码用 `Georgia, "Times New Roman", serif`。

## 页面骨架

1. `header.site-header`：半透明纸底顶栏；左侧蓝色方形品牌块 + 两行课程名，右侧两个药丸（课节 / 页面 ID），下面是 `header-facts`（课节、知识点、来源、先修）。
2. `main` 里先是 hero：大标题 `h1`、`.meta` 学习目标、`.learning-path` 三个药丸。不要生成 `DO ↗` 装饰卡。
3. 三个 `section.lesson-section`，顺序固定，编号 01/02/03：
   - 概念：`.definition` 深墨定义块 + `.contrast-grid` 对比卡 + `.examples-grid` 例子卡 + `.key-note` 提醒；
   - 交互：`.experiment` 左右两栏，左选对象、右看判定，带重置按钮；
   - 即学即测：`.quiz` 整行选项 + 绿/红反馈 + `<details>` 解析。
4. 页脚：来源与 `PG-* / KP-*` 标识。

## 静态组件

模板化内容优先用组件，而不是外部图片或 canvas：

- 内容盒：`.box`、`.box.blue/red/amber/green/dark`；小标题 `.hdg`。
- 对比与误区：`.prob` / `.fix`、`.deb`、`.case`、`.key-note`。
- 流程/架构：`.flow` + `.flow-node` + `.flow-arrow`（静态流程图）；`.step`。
- 数据：普通 `table` / `table.dense`、`.kpi`。
- 强调：`.mk` 荧光笔、`.rd` 红、`.bl` 蓝、`.gr` 绿；引用 `.quote`；代码 `.code`；注释 `.note`；标签 `.pill`、`.tag`。
- 定义块：`.definition` / `.definition-label` / `.definition-main` / `.definition-note`。

## 交互与可访问性

- 只保留页面必需的交互实验与即学即测；不新增 canvas、动画、定时器或额外互动组件。
- 所有交互可重置；按钮可键盘操作；焦点可见（3px 红色 `--red`）。
- 判分必须派发 `course:answer`（`activity_id` / `result` / `misconception`），否则学生端拿不到作答结果。
- 页面零外部依赖：不引字体、图片、外部脚本、iframe，不发 `fetch`。样式与必需脚本全部内联。

## 检查清单

- [ ] 三个区块齐全，编号 01/02/03，`data-node-id` 连续
- [ ] 顶部注释 `<!-- pg: ... kp: ... -->` 与 `<body data-kp>`
- [ ] 至少一个 `ACT-S<课节>-<序号>`，判分派发 `course:answer`
- [ ] 每条结论带 `SRC-*`，引用 `KP-*` / `MIS-*` 均已登记
- [ ] 使用新 tokens 与组件，无紫色/暖纸底、无 canvas/动画
- [ ] 窄屏（≤720px）三列/两列收成一列
- [ ] 与 `tools/check_pages.py` 的静态与浏览器检查兼容

## 怎么被使用

- **自动**：`tools/generate_page.py` 启动时读取同目录 `style-spec.md`，拼进系统提示词；不需要人记得提醒。
- **人工/Agent**：在任务单或对话里引用本 Skill，按上面的令牌和组件写页面。
- **改动**：改 `style-spec.md` 并升 `version`，同时更新本文件与 CHANGELOG；已生成页面不做批量重写，按需重生成。
