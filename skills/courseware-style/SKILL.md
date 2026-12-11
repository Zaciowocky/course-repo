---
name: courseware-style
description: 课件页统一视觉风格（暖纸底、紫色强调、卡片式教学页）。生成 HTML 课件时必须遵循；tools/generate_page.py 会自动把它注入系统提示词。
version: 0.1.0
license: Apache-2.0
metadata:
  owner: spongeok
  contracts: [tools/page_skeleton.md]
  applied_by: tools/generate_page.py
  style_spec: skills/courseware-style/style-spec.md
---

# 课件页视觉风格

## 什么时候用

任何需要生成/重写 HTML 课件页的时候。它只规定“长什么样、怎么排版、用什么组件”，不改变页面骨架、知识点与来源规则（那些在 `tools/page_skeleton.md` 和 `course-material-generator` 里）。

## 风格关键词

暖纸底色、深墨正文、紫色强调、金色点缀、大标题留白、圆角卡片、克制的阴影、无渐变无外部资源。

## 设计令牌

| 变量 | 值 | 用途 |
|---|---|---|
| `--ink` | `#20233a` | 正文 |
| `--muted` | `#656a7f` | 次要信息 |
| `--purple` | `#5a4fce` | 强调、链接、序号 |
| `--purple-dark` | `#4338a6` | hover |
| `--purple-pale` | `#f0eefc` | 序号底、选中底 |
| `--paper` | `#f6f5f0` | 页面底色 |
| `--line` | `#e6e5ec` | 边框 |
| `--green` / `--green-pale` | `#17684d` / `#eaf7ef` | 正确反馈 |
| `--red` / `--red-pale` | `#a53d3d` / `#fff0ef` | 错误反馈 |
| `--shadow` | `0 15px 40px rgba(35,36,64,.055)` | 卡片阴影 |

字体：`-apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif`，行高 1.7。

## 页面骨架

1. `header.site-header`：左侧品牌块（40px 紫底圆角图标 + 两行课程名），右侧两个药丸（课节 / 页面 ID）；下面一行 `header-facts`（课节、知识点、来源依据、先修）。
2. `main` 里先是 hero：大标题 `h1`（右侧留 250px 放装饰卡）、`.meta` 一句学习目标、`.learning-path` 三个药丸。
3. 三个 `section.lesson-section`，顺序固定，编号 01/02/03：
   - 概念：`.definition` 深色定义卡 + `.contrast-grid` 对比卡 + `.examples-grid` 例子卡 + `.key-note` 提醒；
   - 交互：`.experiment` 左右两栏，左选对象、右看判定，带重置按钮；
   - 即学即测：整行选项按钮 + 绿/红反馈 + `<details>` 解析。
4. 页脚：来源与 `PG-* / KP-*` 标识。

## 组件配方

- **区块**：白底、23px 圆角、34px 内边距、1px `--line` 边框、`--shadow`；标题行左侧 43px 紫淡序号方块 + 10px 大写 eyebrow + `h2`，右侧 12px 灰色来源。
- **定义卡**：`#292742` 深底、18px 圆角、27/30 内边距；右上角 220px 半透明引号；关键短语用金色 `#f5d485`。
- **对比卡**：两列，浅底 + 第二张暖白 `#fcfaf5`；小标签紫色/棕色。
- **例子卡**：三列，最小高度 92px，圆角 14。
- **提醒条**：左侧 3px 金色边 `#e2b65d`、底色 `#fff9ec`。
- **实验**：两栏，右栏 `#faf9ff` 淡紫；步骤号 22px 紫淡圆角。
- **测验**：选项整行宽、左对齐、白底细边框；判分后反馈区绿/红；解析放 `<details>`。
- **装饰**：hero 右上角一个 `DO ↗` 卡片，旋转 5°、紫色淡底、28px 圆角、`12px 12px 0 #f2dca6` 偏移阴影；窄屏隐藏。

## 交互与可访问性

- 所有交互可重置；按钮有 `aria-pressed`；焦点可见（3px `#8e82ff`）。
- 判分必须派发 `course:answer`（`activity_id` / `result` / `misconception`），否则学生端拿不到作答。
- 页面零外部依赖：不引字体、图片、脚本、iframe，不发 `fetch`。

## 检查清单

- [ ] 三个区块齐全，编号 01/02/03，`data-node-id` 连续
- [ ] 顶部注释 `<!-- pg: ... kp: ... -->` 与 `<body data-kp>`
- [ ] 至少一个 `ACT-S<课节>-<序号>`，判分派发 `course:answer`
- [ ] 每条结论带 `SRC-*`，引用 `KP-*` / `MIS-*` 均已登记
- [ ] 窄屏（≤720px）三列/两列收成一列，hero 装饰卡隐藏
- [ ] 与 `tools/check_pages.py` 的静态与浏览器检查兼容

## 怎么被使用

- **自动**：`tools/generate_page.py` 启动时读取同目录 `style-spec.md`，拼进系统提示词；不需要人记得提醒。
- **人工/Agent**：在任务单或对话里引用本 Skill，按上面的令牌和组件写页面。
- **改动**：改 `style-spec.md` 并升 `version`，同时更新本文件与 CHANGELOG；已生成页面不做批量重写，按需重生成。
