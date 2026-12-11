# 课件页面骨架规范（生成器必读）

> 从 materials/ 现有 8 页提炼的硬性格式。生成的页面必须逐条满足，否则静态自检不通过。

## 文件级要求

1. 标准 HTML5：`<!DOCTYPE html>`、`<html lang="zh-CN">`、`<meta charset="utf-8">`、viewport meta。
2. `<title>` 格式：`PG-S<课节>-<序号> 页面标题`。
3. **零外部依赖**：禁止 `<script src>`、`<link href>`、`<iframe>`、外链图片、`@import`、`fetch(`、`XMLHttpRequest`。样式与脚本全部内联，页面双击即可离线打开。
4. `<body data-kp="KP-...">`，body 内第一行注释：`<!-- pg: PG-Sxx-xxx kp: KP-xxx -->`；一页多知识点时追加 `kps: KP-a, KP-b`（主知识点排第一）。
5. header 块注明：课程、课节、知识点、页面 ID、来源依据（SRC-xxx）、先修。

## 一页多知识点（可选，2–3 个）

- 头注释写全：`<!-- pg: PG-S01-001 kp: KP-A kps: KP-A, KP-B -->`；`<body data-kp>` 仍用主知识点。
- 每个知识点一个 `<section data-kp="KP-...">`，小节内自带概念讲解 + 即学即测；交互实验可以共用一节（不带 `data-kp`）。
- 每个知识点小节必须有**自己的** `ACT-S<课节>-<序号>`，并各自派发 `course:answer`；判分归到本小节的知识点。
- 不允许把两个知识点塞进同一个 ACT；也不允许某个知识点没有自己的小节与测验；**不要把测验集中在页面末尾的公共小节**。

## 页面结构（三段式，顺序固定）

```
<main>
  <h1>页面标题</h1>
  <p class="meta">对应知识点、教学目标</p>
  <section data-node-id="NODE-Sxx-xxx">一、概念讲解（必有）</section>
  <section data-node-id="NODE-Sxx-xxx">二、交互实验（必有）</section>
  <section data-node-id="NODE-Sxx-xxx">三、即学即测（必有）</section>
</main>
<script>/* 内联交互逻辑 */</script>
```

- 每个 section 带 `data-node-id="NODE-S<课节>-<三位序号>"`，课节号必须与页面一致，供学生端挂载补充。
- 可增加 section（如辨析、拓展），但三段不可缺。

## 交互实验的要求

- 开头用一行说明：**判断什么、能改什么、观察什么、如何独立验证**。
- 必须有"重置"能力，刷新或点按钮后可重来。
- 反馈用 `.feedback` + `.ok` / `.bad` 样式类。

## 即学即测（ACT）的要求

- 标题格式：`即学即测（ACT-S<课节>-<三位序号>）`，ACT 编号顺延、不新造前缀。
- 选择题点选即时反馈；`<details>` 内含**答案要点与解析**。
- 统一测验 DOM：`<div class="quiz" data-quiz="ACT-...">` 包住 `button.quiz-option[data-index]`，反馈放在紧随其后的 `.feedback`；不要混用 `data-activity` / `.option` 等别名。
- 解析必须标注**易错点对应的误区编码**（如 `MIS-RAG-001-01`），编码只能来自知识库已登记条目。

### 学习事件：判分后派发 course:answer（必有，学生端工作台依赖）

每次判分（无论对错）都要向页面派发学习事件，否则学生端拿不到作答结果：

```js
document.dispatchEvent(new CustomEvent('course:answer', {detail: {
  activity_id: 'ACT-S02-001',   // 本测的 ACT 编号
  result: ok,                   // 布尔：答对 true / 答错 false
  misconception: ok ? null : misCode  // 答错时给该选项对应的 MIS 编码；无对应记 'other'
}}));
```

- 每个错误选项→误区编码的映射写成一个查表对象（如 `const quizMis={0:'MIS-RAG-005-01',3:'other'}`），编码同样只能来自知识库。
- 参考实现：`materials/S02/pg-001.html` 的即学即测段。
- 交互实验（非 ACT）不派发；一次判分只派发一次，重置后再次判分再派发。

## 内容红线

- 每条结论可回查已登记的 `SRC-*`，禁止编造来源。
- 语言口语化、幽默友好，但不牺牲准确性。
- 只输出 HTML 文件本身，不要任何解释性文字。
