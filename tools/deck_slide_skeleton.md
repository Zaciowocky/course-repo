# 放映幻灯片骨架规范（s-push-v1）

## 输出格式

只输出一个 JSON 数组，不要解释、不要 Markdown 代码围栏。数组长度必须等于要求的张数。每项：

```json
{"title": "本张标题", "html": "本张幻灯片的 HTML 片段"}
```

`html` 是**单张幻灯片的内容片段**，不是完整文档。不要包含：

- 外层 `<div class="slide">`（播放器会包）；
- `<html>`、`<head>`、`<body>`、`<!DOCTYPE>`、`<style>`、`<link>`、`<iframe>`、`<script>` 或任何事件处理属性；
- 反引号 `` ` `` 或模板插值 `${...}`（片段会被放入 JS 模板字符串）；
- 外部图片、字体、脚本、样式或网络请求；
- 代码围栏、`S.push(...)`、`data-node-id`、ACT 编号或测验界面。

## 画面与排版

- 画布固定 1280×720；播放器已提供 padding 56px 76px 78px。内容要在这块区域内完整显示。
- 用 `<div class="body-wrap">` 包住主体；需要居中时加 `center`。
- 可在顶部用 `<div class="tag"><span class="num">01</span><span class="txt">小标题</span><div class="rule"></div></div>`。
- 标题用 `<h1>`（36–42px）或 `<h1 class="tight">`；小节标题用 `<h2>`；正文用 `<p class="body">` 或 `.sub`。不要用小于 14px 的字。
- 每张只讲一个重点。优先用短句、对比、步骤和少量示例；不要塞入大段课文。

## 可用组件（模板已提供样式）

- 卡片：`<div class="box">`，变异体为 `box blue/red/amber/green/dark`；卡片标题用 `<h3>`，小标题用 `.hdg`。
- 两栏/三栏：`<div class="cols"><div>…</div><div>…</div></div>` 或 `card-grid`（加 `three` 为三栏）。
- 问题与修正：`<div class="prob"><div class="l">常见误区</div><div class="t">…</div></div>`；修正用 `fix`。
- 对照：`<div class="deb"><div class="a"><h3>…</h3>…</div><div class="b"><h3>…</h3>…</div></div>`。
- 案例：`<div class="case"><div class="hd">标题</div><div class="bd">…</div></div>`。
- 步骤：`<div class="step"><div class="n">1</div><div>…</div></div>`。
- 流程图/架构图：`<div class="flow"><div class="flow-node"><div class="l">输入</div>…</div><div class="flow-arrow">→</div>…</div>`；节点可加 `blue` / `red`。只做静态图示，不用 canvas 或脚本。
- 代码：`<pre class="code">…</pre>` 或行内 `<code>`；代码里不要使用反引号。
- 表格：普通 `<table>`；强调行可用 `table.dense`。
- 列表：`<ul class="pl">`，可用 `li.x`（错误）和 `li.g`（正确）。
- 引用/要点：`.quote`；数字卡片 `.kpi`（内含 `.item/.n/.l`）。
- 标记：`.mk` 荧光笔、`.rd` 红、`.bl` 蓝、`.gr` 绿；补充说明 `.note`；小标签 `.pill`。
- 允许少量内联样式微调间距；不要引入模板外资源。

## 内容要求

- 覆盖该知识点的全部教学目标；至少体现一个易错点（如有 misconceptions）。
- 用具体例子或对比把抽象概念落地；不要编造知识点之外的“事实”。
- 需要引用来源时只写来源编号（如 `SRC-001`），不要编 URL。
- 不要求课堂答题或互动；这是纯阅读放映课件，学习信号由学生点“这页不懂”产生。
