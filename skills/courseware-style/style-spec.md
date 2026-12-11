# 课件页视觉规范（courseware-style v0.1.0）

生成课件 HTML 时必须遵守以下视觉规范；页面结构、知识点与来源规则仍以任务单里的《页面骨架规范》为准。

## 硬约束

- 单个完整 HTML 文件，`<style>` 内联，零外部依赖（不引字体/图片/脚本/iframe，不发 fetch）。
- 结构：`header.site-header` + `main`（hero + 知识点区块）。
- 单知识点页：三个 `section.lesson-section`，顺序：概念 / 交互 / 即学即测。
- 一页多知识点（2–3 个）：每个知识点一个 `<section class="lesson-section" data-kp="KP-...">`，小节内包含概念讲解与该知识点的即学即测；交互实验可共用一节（不带 `data-kp`）。每个知识点小节都要有自己的 `ACT` 与 `course:answer`。
- 每个 section 有 `data-node-id="NODE-S<课节>-<序号>"`；`<body data-kp="KP-...">` 用主知识点；顶部注释 `<!-- pg: ... kp: ... kps: ... -->`。
- 只输出 HTML，不解释、不加 Markdown 围栏。

## 设计令牌（必须原样使用这些变量名与色值）

```css
:root{
  --ink:#20233a; --muted:#656a7f;
  --purple:#5a4fce; --purple-dark:#4338a6; --purple-pale:#f0eefc;
  --paper:#f6f5f0; --line:#e6e5ec; --white:#fff;
  --green:#17684d; --green-pale:#eaf7ef;
  --red:#a53d3d; --red-pale:#fff0ef;
  --shadow:0 15px 40px rgba(35,36,64,.055);
}
```

字体：`-apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif`；行高 1.7；焦点可见 3px `#8e82ff`。

## 版式

- `.header-inner, main`：`width:min(1120px, calc(100% - 48px)); margin:0 auto`；`main` 上内边距 66px。
- header：白 90% 底、下边框、76px 高；左侧品牌 40px 紫底圆角图标 + 两行字；右侧两个药丸（课节 / 页面 ID）；下面 `.header-facts` 一行（课节、知识点、来源、先修）。
- hero `h1`：`clamp(38px,5.4vw,64px)`，`letter-spacing:-.055em`，右侧留 250px；关键词 `span.accent` 紫色，句末 `span.dot` 金色 `#efb95e`。
- `h1::after`：右上角装饰卡，内容 `DO ↗`，195×160、旋转 5°、`#eae7fb` 底、28px 圆角、`12px 12px 0 #f2dca6` 偏移阴影、54px 800 字重；≤720px 隐藏。
- `.meta`：15px，`--muted`，最大 700px；`.learning-path` 三个药丸链接（01/02/03）。
- `.lesson-section`：白底、23px 圆角、34px 内边距、1px `--line` 边框、`--shadow`、`margin-top:20px`。
- `.section-heading`：左侧 `.section-number`（43px 紫淡圆角方块、800）+ `.eyebrow`（10px 大写、字距 .14em）+ `h2`（`clamp(20px,2.5vw,25px)`）；右侧 `.source` 12px 灰色。

## 组件

- `.definition`：`#292742` 深底、18px 圆角、27/30 内边距；右上角 220px 半透明引号（Georgia）；`.definition-label` 11px 紫淡；`.definition-main` `clamp(23px,3.3vw,34px)` 800、`strong` 金色 `#f5d485`。
- `.contrast-grid`：2 列；`.contrast-card` 圆角 16、浅底，第二张暖白 `#fcfaf5`；`.card-label` 11px 紫/棕。
- `.examples-grid`：3 列；`.example-card` 最小高度 92、圆角 14、细边框。
- `.key-note`：左 3px `#e2b65d` 边、`#fff9ec` 底、圆角 `0 10px 10px 0`。
- `.experiment`：2 列、圆角 17、细边框；右栏 `#faf9ff`；`.step-number` 22px 紫淡圆角。
- 测验：统一结构 `<div class="quiz" data-quiz="ACT-...">` + `button.quiz-option[data-index]`，紧随其后一个 `.feedback`，解析放 `<details>`。选项整行宽、左对齐、白底细边框；反馈 `.ok` 绿 / `.bad` 红。
- 页脚：来源与 `PG-* / KP-*`，12px 灰色。

## 交互

- 实验有重置按钮，所有状态可键盘操作。
- 即学即测判分后必须 `document.dispatchEvent(new CustomEvent("course:answer",{detail:{activity_id,result,misconception}}))`。
- 不引入任何网络请求。

## 自检

三个 section 齐全、节点 ID 连续、ACT 编号、来源可回查、无外部资源；≤720px 时网格收成一列、hero 装饰卡隐藏。
