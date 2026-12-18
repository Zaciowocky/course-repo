# 课件页视觉规范（courseware-style v0.2.0）

本规范从放映课件样例提炼，适用于教师端生成的单页 HTML 课件。页面结构、知识点、来源与检查仍以 `tools/page_skeleton.md` 和 `course-material-generator` 为准。

## 硬约束

- 单个完整 HTML5 文件，`<style>` 内联，零外部依赖（不引字体/图片/外部脚本/iframe，不发 fetch、`@import` 或 XMLHttpRequest）。
- 顶部注释 `<!-- pg: ... kp: ... -->`；`<body data-kp="KP-...">`；`header.site-header` + `main`（hero + 知识点区块）。
- 单知识点页：三个 `section.lesson-section`，顺序固定为概念讲解 / 交互实验 / 即学即测。
- 一页多知识点（2–3 个）：每个知识点一个 `<section class="lesson-section" data-kp="KP-...">`，小节内包含概念讲解与该知识点的即学即测；交互实验可共用一节（不带 `data-kp`）。每个知识点小节都要有自己的 `ACT` 与 `course:answer`。
- 每个 section 有 `data-node-id="NODE-S<课节>-<序号>"`；`<body data-kp="KP-...">` 用主知识点。
- 只使用内联脚本完成页面必需的实验与测验；**不使用 canvas、动画或额外的互动组件**。静态图示用 `.flow`、`.box`、`.cols`、表格等组件完成。
- 判分后必须派发 `course:answer`；页面外不联网，不写 cookie。
- 只输出 HTML，不解释、不加 Markdown 围栏。

## 设计令牌（必须原样使用这些变量名与色值）

```css
:root{
  --paper:#E7ECF3; --paper-2:#F4F7FA; --grid:#D2DBE7; --grid-bold:#C2CEDE;
  --ink:#152438; --ink-2:#41556F; --ink-3:#7488A1;
  --blue:#1D5FC4; --blue-soft:#D6E3F8; --red:#C4342A; --red-soft:#F7DDDA;
  --mark:#FFE486; --green:#1F7A5C; --amber:#B5761A; --line:#BFCAD9; --white:#fff;
  --sans:"PingFang SC","Hiragino Sans GB","Source Han Sans SC","Noto Sans CJK SC","Microsoft YaHei",system-ui,sans-serif;
  --math:Georgia,"Times New Roman",serif;
}
```

页面底：浅蓝灰方格纸，深墨蓝正文，蓝色主强调，红色纠错，黄色荧光笔。标题留白、扁平内容盒、清晰的左右/上下对比；不使用紫色或暖纸底。

```css
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{
  margin:0;min-height:100vh;color:var(--ink);font-family:var(--sans);line-height:1.7;
  background-color:var(--paper);
  background-image:linear-gradient(var(--grid) 1px,transparent 1px),linear-gradient(90deg,var(--grid) 1px,transparent 1px),
    linear-gradient(var(--grid-bold) 1px,transparent 1px),linear-gradient(90deg,var(--grid-bold) 1px,transparent 1px);
  background-size:24px 24px,24px 24px,120px 120px,120px 120px;background-attachment:fixed;
}
button,input,textarea{font:inherit}
button{cursor:pointer}
:focus-visible{outline:3px solid var(--red);outline-offset:3px}
```

字体：无衬线正文用 `--sans`；公式、数字、页内数学排版用 `--math`。`b` 用深墨，深色底上的 `b` 用白色。

## 页面版式

- `.site-header`：半透明纸底顶栏，底部 1px `--line` 边；`.header-inner` 与 `main` 同宽。
- `.header-inner, main`：`width:min(1120px, calc(100% - 48px)); margin:0 auto`；`main` 上下留白 46px / 72px。
- header：`.brand` 左侧 40px 蓝色方形标记 + 两行课程名；右侧两个 `.pill`（课节 / 页面 ID）；下面 `.header-facts` 一行（课节、知识点、来源、先修）。
- `.brand-mark`：蓝底白字、方形，不用圆角。
- hero：`h1` 用 `clamp(38px,4.2vw,50px)`、字重 700、行高 1.25；关键词用 `.bl` 蓝色、`.rd` 红色、`.mk` 黄色荧光笔。**不要生成 hero 右上角的 “DO ↗” 装饰卡。**
- `.meta`：17px、`--ink-2`、最大 760px；`.learning-path` 三个药丸式链接，白底细边框、无圆角。
- `.lesson-section`：`--paper-2` 或白色半透明底、1px `--line` 边、直角、无阴影、内边距 `28px 32px`、`margin-top:18px`。
- `.section-heading`：左侧 `.section-number`（43px 方形、白底、蓝色数字、细边框）+ `.eyebrow`（11px 大写、蓝色字距）+ `h2`（`clamp(20px,2.5vw,26px)`，深墨）；右侧 `.source` 用 12px `--ink-3`。
- `.page-footer`：来源与 `PG-* / KP-*`，12px `--ink-3`；不要加超大留白。

## 静态内容组件

这些组件是页面风格的积木；优先用它们，而不是引入外部图片或 canvas。

```css
.tag{display:flex;align-items:baseline;gap:12px;margin-bottom:18px}
.tag .num{font-family:var(--math);font-size:15px;color:var(--blue);letter-spacing:.04em}
.tag .txt{font-size:14px;color:var(--ink-3);letter-spacing:.06em}
.tag .rule{flex:1;height:1px;background:var(--line)}
.box{background:var(--paper-2);border:1px solid var(--line);padding:18px 22px}
.box.blue{border-color:#A9C4EC;background:#EAF1FC}
.box.red{border-color:#E4B2AC;background:#FCEFED}
.box.amber{border-color:#DEC08A;background:#FDF4E3}
.box.green{border-color:#9CC7B4;background:#E6F3EC}
.box.dark{background:var(--ink);border:none;color:#DCE5F0}
.box.dark b{color:#fff}
.box h3{font-size:17px;margin-bottom:9px;font-weight:700}
.hdg{font-size:15px;color:var(--ink-3);margin-bottom:10px;font-weight:600}
.cols{display:flex;gap:20px;align-items:stretch}
.cols>*{flex:1;min-width:0}
.card-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.card-grid.three{grid-template-columns:repeat(3,minmax(0,1fr))}
.prob{border-left:4px solid var(--red);padding:14px 0 14px 20px;background:linear-gradient(90deg,var(--red-soft),transparent 70%)}
.prob .l{font-size:14px;color:var(--red);font-weight:700;margin-bottom:6px}
.prob .t{font-size:19px;line-height:1.5;color:var(--ink)}
.fix{border-left:4px solid var(--blue);padding:14px 0 14px 20px;background:linear-gradient(90deg,var(--blue-soft),transparent 70%)}
.fix .l{font-size:14px;color:var(--blue);font-weight:700;margin-bottom:6px}
.fix .t{font-size:19px;line-height:1.5;color:var(--ink)}
.case{border:1px solid var(--line);background:#fff;padding:0;overflow:hidden}
.case .hd{background:var(--ink);color:#fff;padding:8px 16px;font-size:14px;font-weight:600;display:flex;justify-content:space-between}
.case .hd span{color:#9FB2C9;font-weight:400}
.case .bd{padding:14px 18px;font-size:15px;line-height:1.7;color:var(--ink-2)}
.deb{display:flex;gap:0;align-items:stretch}
.deb>div{flex:1;padding:14px 18px}
.deb .a{background:#EAF1FC;border-left:4px solid var(--blue)}
.deb .b{background:#FCEFED;border-left:4px solid var(--red)}
.deb h3{font-size:15px;margin-bottom:8px}
.step{display:flex;gap:14px;align-items:flex-start;padding:10px 0;border-bottom:1px solid var(--line)}
.step .n{width:28px;height:28px;flex:none;background:var(--blue);color:#fff;font-family:var(--math);display:flex;align-items:center;justify-content:center;font-size:14px}
.step:last-child{border-bottom:none}
.pill{border:1px solid var(--line);background:#fff;padding:7px 12px;font-size:14px;color:var(--ink-2)}
.quote{border-left:3px solid var(--blue);padding:10px 0 10px 18px;font-family:var(--math);font-size:21px;line-height:1.5;color:var(--ink)}
.kpi{display:flex;gap:16px;flex-wrap:wrap}
.kpi .item{flex:1;min-width:170px;background:#fff;border:1px solid var(--line);padding:14px 16px}
.kpi .item .n{font-family:var(--math);font-size:28px;color:var(--blue)}
.kpi .item .l{font-size:13px;color:var(--ink-3);margin-bottom:4px}
.code{background:#0F1B2D;color:#DCE6F3;border-left:4px solid var(--blue);padding:14px 18px;font:14px/1.55 ui-monospace,Menlo,Consolas,monospace;white-space:pre-wrap;overflow:auto}
.note{font-size:14px;line-height:1.6;color:var(--ink-3);margin-top:12px;border-top:1px solid var(--line);padding-top:10px}
.flow{display:flex;align-items:stretch;gap:10px;flex-wrap:wrap}
.flow-node{flex:1;min-width:130px;background:#fff;border:1px solid var(--line);padding:12px 14px;font-size:14px;line-height:1.5}
.flow-node.blue{background:var(--blue-soft);border-color:#A9C4EC}
.flow-node.red{background:var(--red-soft);border-color:#E4B2AC}
.flow-node .l{font-size:12px;color:var(--ink-3);margin-bottom:4px}
.flow-arrow{align-self:center;color:var(--ink-3);font-family:var(--math);font-size:20px}
ul.pl{list-style:none;font-size:17px;line-height:1.8;color:var(--ink-2)}
ul.pl li{padding-left:24px;position:relative;margin-bottom:5px}
ul.pl li::before{content:"";position:absolute;left:4px;top:12px;width:7px;height:7px;background:var(--blue)}
ul.pl li.x::before{background:var(--red)}
ul.pl li.g::before{background:var(--green)}
.mk{background:linear-gradient(transparent 58%,var(--mark) 58%,var(--mark) 94%,transparent 94%);padding:0 2px;font-weight:600;color:var(--ink)}
.rd{color:var(--red);font-weight:600}.bl{color:var(--blue);font-weight:600}.gr{color:var(--green);font-weight:600}
.accent{color:var(--blue);font-weight:700}.dot{color:var(--red)}
table{border-collapse:collapse;width:100%;font-size:16px}
th{text-align:left;font-weight:600;color:var(--ink-3);font-size:14px;padding:8px 13px;border-bottom:2px solid var(--line)}
td{padding:10px 13px;border-bottom:1px solid var(--line);color:var(--ink-2);vertical-align:top;line-height:1.55}
table.dense td{padding:6px 11px;line-height:1.45}
table.dense th{padding:5px 11px}
tr:last-child td{border-bottom:none}
```

固定页面组件（`.definition`、`.contrast-grid`、`.examples-grid`、`.key-note`）继续使用以下样式：

```css
.definition{background:var(--ink);color:#DCE5F0;padding:27px 30px;border-left:4px solid var(--blue)}
.definition-label{font-size:11px;letter-spacing:.14em;color:var(--blue-soft);text-transform:uppercase}
.definition-main{font-size:clamp(22px,3vw,31px);line-height:1.35;font-weight:800;margin-top:8px}
.definition-main strong{color:var(--mark)}
.definition-note{font-size:14px;color:#9FB2C9;margin-top:10px}
.contrast-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.contrast-card{background:#fff;border:1px solid var(--line);padding:18px 20px}
.contrast-card:nth-child(2){background:var(--paper-2)}
.card-label{font-size:11px;letter-spacing:.12em;color:var(--blue);font-weight:700}
.examples-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
.example-card{min-height:92px;background:#fff;border:1px solid var(--line);padding:14px 16px}
.key-note{border-left:3px solid var(--amber);background:#FFF7E6;padding:13px 16px}
```

## 交互实验与即学即测（仍为必需）

- `.experiment` 两栏：`.experiment-pane` 交替使用白底与 `--paper-2` 底；`button` 为蓝底白字、方块、14px；`.reset-button` 可用 `button.ghost`（透明底蓝字）。选中态用 `--blue-soft` 与蓝色边框。
- `.step-number`：22px 方形，蓝底白字；`.step-title` / `.step-hint` 用深墨与 `--ink-3`。
- `.quiz`：白底细边框；`.quiz-option` 整行宽、左对齐、白底、1px 边框、方块；`.option-letter` 用 `--math`、蓝色；`.feedback.ok` 绿色、`.feedback.bad` 红色；解析放 `details.answer-details`。
- 所有交互必须可重置、可键盘操作；判分后派发 `course:answer`。
- 不使用 `canvas`、动画、额外的时钟/定时器或网络请求。

## 响应式

`@media (max-width:720px)`：`.cols`、`.card-grid`、`.contrast-grid`、`.examples-grid`、`.deb` 收成一列；header 可换行；`h1` 缩小到 32px；`.lesson-section` 内边距缩至 20px。hero 无装饰卡；不要因隐藏 CSS 而丢失内容。

## 自检

三 section 齐全、节点 ID 连续、ACT 编号、来源可回查、无外部资源、无 canvas/动画；`course:answer` 必须存在；≤720px 时网格收成一列。
