# 放映模式（deck mode）契约草案 v0.1

> 状态：**草案，待确认**；分支 `task/deck-player` 已按本草案做出可运行的第一版（见第 11 节）。起草：邢家鑫（中枢）。
> 需要确认：谢文博（课件导入 / 清单 / mcp-tools / 教师端）、陈奕霖（overlay / events / 预生成 / 画像）。
> 契约改动在 `task/deck-player` 里单独一个提交，方便所有者逐条审；不同意的地方直接在 PR 里改或打回（见第 9 节的差异清单）。

## 0. 一句话

学生在工作台上像看普通 PPT 一样一页页看课件；学伴根据画像**提前**插好补充页、给每页准备好题和解析；
学生哪页不懂点一下就看到为他准备的题和解析，还不懂就直接问学伴；所有操作记在本机，
用来更新画像、生成报告交给中枢和老师。

放映模式是**纯阅读模式（`docs/reading-mode.md`）的扩展**：课件不需要 ACT、原 HTML 不改、补充只存本机，
这些规则全部沿用。不同点只有四个：

| | 纯阅读模式（已有） | 放映模式（本草案） |
|---|---|---|
| 课件形态 | 每页一个 HTML，滚动阅读 | 一个 deck.html，翻页放映 |
| 补充生成 | 打开某页时懒生成 | 进入课节时**按画像批量预生成** |
| 补充内容 | 只给阅读材料，不出题 | 插页 + **题和解析**（这页不懂时看） |
| 画像 | 展开不回写 BKT | **做题结果回写 BKT**，展开/提问只算纠结信号 |

## 1. 学生看到什么

1. 工作台中间是放映器：显示 deck 当前页，←/→/空格翻页、F 全屏，顶部是进度条（沿用模板自带的分区进度 `P`）。
2. 学伴插的页是**真正的一页幻灯片**，插在对应页后面，右上角有“学伴补充”角标；不占原课件页码。
3. 每页右下有“这页不懂”按钮。点开后右侧抽屉显示这页预生成的 2–3 道题：先做题，做完显示解析和要点；
   抽屉底部有“还是不懂，问学伴”，带着这页上下文进入对话。
4. 右侧学伴面板任何时候都能直接提问，不必先点“这页不懂”。
5. 已掌握（transfer）的页，点“这页不懂”不出基础题，显示一道迁移题或直接引导问学伴。

## 2. 课件与清单（所有者：谢文博）

**源格式：HTML deck**。以仓库里的模板 `courses/llm-chatgpt/materials/chatgpt/deck.html` 为准，约定叫 `s-push-v1`：

- 幻灯片用 `S.push({p: 分区下标, d: 是否分节页, h: \`HTML\`})` 依次登记；
- 播放器支持 `#pN` 深链接直接打开第 N 页（从 1 数）；
- 每次翻页向父窗口发 `postMessage({type: 'deck-page', page: N, total})`；
- 课件里的 canvas 绘图由 `init()` 链按页初始化，插页不能依赖它。

PPT 或别的 HTML 导入，由导入工具转成同样的约定，工作台只认 `s-push-v1`。

**清单（manifest）建议新增：**

```yaml
mode: deck                      # 新取值；check_pages / revise_page 按 reading 处理（不要求 ACT）
deck:
  file: materials/chatgpt/deck.html
  api: s-push-v1
  slides: 132                   # 原课件页数，不含学伴插页
pages:
- id: PG-S01-001
  file: materials/S01/pg-001.html   # 保留：教师端单页预览、修订仍用它
  slide: 1                          # 新增：这一页在 deck 里的序号（从 1 数）
  kp: KP-LLM-001
  ...
```

规则：一张幻灯片 = 一个 PG 页，`PG` 编号和 `slide` 一一对应、不跳号。老师改课仍按 PG 页修订，
发布时 `build_manifest.py` 校验 `slides` 与 `pages` 数量一致。

## 3. 补充（所有者：陈奕霖）

新增两种 `kind`，**不新增 block 类型**，全部复用现有的 `html_block / choice_block / reveal_block`。

### 3.1 `insert_slide`（学伴插页）

- `page_id`：插在**这一页之后**；同一页后有多张插页按 `generated_at` 排序；
- `blocks`：恰好 1 个 `html_block`，按现有规则是受限标签、不带任何属性；工作台把它套进模板的页眉和标题里，显示成一页幻灯片；
- 什么时候生成：该页知识点是 `gap`，或先修知识点有缺口时补一页先修（等同原来的 `prerequisite_patch`，换成插页形态）；
- 每个知识点在一个课节里**最多插 1 页**，避免课件被插得面目全非。

### 3.2 `explain_pack`（这页不懂时看的题和解析）

- `page_id`：绑定这一页；
- `blocks`：2–3 个 `choice_block`（`item_kind: followup`，每个选项可带 `misconception`，`explanation` 就是解析），
  可选 1 个 `reveal_block` 放“这页要点”；
- 题目必须围绕这一页的内容出，不能只围绕知识点泛泛出题；所以题包**不要求**覆盖知识点的全部目标（插页仍要）；
- 题数、`item_kind`、`is_transfer` 按 `state-gate.yaml` 的 `deck_pregen` 写入前逐项核对，题目不能重复。

### 3.3 触发字段

`trigger.reason` 建议新增 `pregen`（按画像预生成），`event_ids` 可为空；
`trigger.state` 用**真实档位**，并新增 `unseen`（还没作答、或证据不足待确认），以便 schema 和 `state-gate.yaml` 照常放行。

### 3.4 预生成规则

| 该页知识点档位 | explain_pack | insert_slide |
|---|---|---|
| unseen / gap | 2–3 道基础题 + 要点 | 有先修缺口时插 1 页先修 |
| partial | 2 道变式题，优先针对已记录的 misconception | 不插 |
| transfer | 1 道迁移题（或不生成，只引导问学伴） | 不插 |

- **时机**：进入课节时，先生成全部插页（≤ 知识点数），再从当前页往后按窗口生成 explain_pack（建议当前页 + 后 10 页），
  学生翻页时后台补齐下一窗口；
- **批量**：同一知识点的连续几页一次调用生成，降低调用次数（具体批大小由陈奕霖定）；
- **复用键**：`(course_version, page_id, kp_rev, state, sorted(misconceptions), page_hash)`，任一变化才重新生成；
- **缓存**：沿用 `_overlay/<course>/<page>/<OV-id>.json`；
- **兜底**：学生点“这页不懂”时 pack 还没好，抽屉显示“正在准备”，同时直接打开学伴对话，不让学生干等。

## 4. 事件（所有者：陈奕霖）

尽量复用已有 op，只加 1 个 op 和 1 个属性：

| 行为 | op | 要点 |
|---|---|---|
| 翻到原课件页 / 离开 | `page_enter` / `page_leave` | `page_id` = 该页，`duration_s` 照旧 |
| 翻到学伴插页 / 离开 | `page_enter` / `page_leave` | `page_id` = 锚点页，另带 `overlay_id`；`kp_id` 是插页讲的知识点。不算进过锚点页 |
| 点“这页不懂” | `overlay_reveal` | 纯阅读模式也记这个；events v0.3 已登记 |
| 做 pack 里的题 | `answer` | 带 `overlay_id / item_hash / item_kind / result / misconception`，**进 BKT**；同一道题只算第一次 |
| 改答案 | `answer_change` | 照旧 |
| 问学伴 | `ask` | 带 `page_id`；从抽屉进入的再带 `overlay_id` |
| 跳回看过的页 | `revisit` | 照旧 |

## 5. 画像更新（所有者：陈奕霖）

- pack 里的作答是**正式证据**，更新 BKT；同一道题答完就看得到解析，所以只算第一次，之后再答只计次数；
- `overlay_reveal`、`ask`、`revisit`、停留时长只算**纠结信号**，不直接改掌握度，可用于下一次预生成时调档；
- **没点“这页不懂” ≠ 已掌握**：没有作答证据的知识点保持原档位。

## 6. 上报与中枢（所有者：邢家鑫；report.schema 与谢文博共管）

报告 `reading.pages[]` 增加可选字段（旧报告不受影响）：

```json
{"page_id": "PG-S01-012", "kp_id": "KP-LLM-003",
 "visits": 2, "reveals": 1,
 "dwell_s": 74, "inserted_views": 1,
 "pack_answers": 3, "pack_correct": 1, "asks": 2}
```

- 放映模式的 `kp_stats` **不再为空**：只用 pack 作答算，没有作答的知识点不出现；
- 补充的正文、学生提问原文**不上报**，只上报次数、overlay id 和 misconception 编码；
- 中枢 `reading_view` 聚合上述字段，班级视图按页给出：浏览人数、“不懂”率（reveals/visits）、pack 正确率、提问数；
  “不懂”率高的页标出来，供老师修订。

## 7. 教师端（所有者：谢文博）

- 班级页新增“按页统计”：按“不懂”率排序，点开看该页的常见误区编码；
- 修订课件时可直接选“不懂率最高的几页”作为修订对象（接现有的“按班级反馈修订”）。

## 8. 分工与顺序

| 顺序 | 内容 | 负责 |
|---|---|---|
| 1 | 本契约确认，改 overlay / events / manifest / report schema | 陈奕霖、谢文博、邢家鑫 |
| 2 | 放映器页面（工作台里加载 deck、注入插页、抽屉、学伴面板）+ 上报与中枢聚合 | 邢家鑫 |
| 3 | 预生成（插页 + pack）与画像更新 | 陈奕霖 |
| 4 | HTML/PPT 导入成 `s-push-v1`、清单 `deck/slide` 字段、教师端按页统计 | 谢文博 |
| 5 | 用 LLM 课件真跑一遍（真模型；DeepSeek key 由各自本机环境变量提供，不进仓库） | 全员 |

第 2、3、4 步可以并行：放映器先用替身学伴（`--standin`）出的假 pack 联调。

**插页怎么进 deck（实现说明，供参考）**：工作台服务 deck.html 时在 `S` 登记完、播放器启动前注入一段脚本，
按插页的锚点用 `S.splice` 把它们插进去；外层工作台监听 `deck-page` 消息，把放映序号换算回 `PG` 页或 `overlay_id`。
deck 文件本身不改。

## 9. 需要所有者改的契约（差异清单）

| 文件 | 改动 | 所有者 |
|---|---|---|
| `contracts/overlay.schema.json` | `kind` 加 `insert_slide`、`explain_pack`；`trigger.reason` 加 `pregen` | 陈奕霖 |
| `contracts/state-gate.yaml` | 两种新 kind 的放行档位（见 3.4） | 陈奕霖 |
| `contracts/events.schema.json` | `op` 加 `overlay_reveal`；新增可选属性 `overlay_id` | 陈奕霖 |
| `contracts/manifest.schema.json` | `mode` 加 `deck`；顶层 `deck{file,api,slides}`；页面 `slide` | 谢文博 |
| `contracts/report.schema.json` | `reading.pages[]` 加 `dwell_s / inserted_views / pack_answers / pack_correct / asks` | 邢家鑫、谢文博 |
| `contracts/mcp-tools.yaml` | 班级视图返回按页统计 | 谢文博 |

## 10. 待确认的问题

1. 插页数量上限：每知识点每课节 1 页，够不够？
2. transfer 档点“这页不懂”：出 1 道迁移题，还是直接进学伴对话？
3. 预生成窗口：当前页 + 后 10 页是否合适（DeepSeek 调用量和等待时间）？
4. 老师要不要能看到某个学生的插页/题目内容（目前设计是不上报正文）？
5. 课节划分：LLM 课件 132 页都在 S01，是否拆成几个课节以便按课节预生成？

## 11. 第一版实现（分支 `task/deck-player`）

- **工作台**：`/deck` 放映页（左边放映，下面整门课进度条——一格一页，看过的按这一章的档位上色，点一格跳到那页；右边“这页不懂 / 问学伴”可以收起，插页带“学伴补充”角标）；
  `/deck/frame` 送出插好学伴插页的 deck；`GET /api/deck`、`POST /api/deck/prepare`。代码在
  `student/workbench/deck.py`、`static/deck.*`，预生成规则在 `generate.py` 的 `plan_deck`。
- **课件识别**：清单还没有 `deck` / `slide` 字段，先从外壳页的 `<iframe src="...deck.html#pN">` 认；清单加了字段后优先用清单。
- **学伴**：替身（`--standin`）和真学伴（`--hermes`）都会出插页和题包。真学伴写完先自查一遍格式、题数、题型、
  是否恰好一个正确答案，不对就重写一次，还不对才降级；选项顺序由工作台打乱。在放映页提问时，学伴看得到这一页的文字。
- **契约改动**（本分支里，等所有者确认）：overlay.schema 加两种 kind、`pregen`、`unseen`；state-gate 加 `deck_pregen`；
  check_overlay 加插页 / 题包的形状检查；report.schema 的 `reading.pages[]` 加 4 个可选字段；中枢 `reading_view` 加总。
- **已补（task/deck-followups）**：插页浏览次数进报告（`inserted_views`，记在锚点页上，不算进这一页的 visits）、中枢加总；
  补充带 `page_hash`，老师改了这一页的字，旧插页 / 题包不再展示、重新生成；题包没备成时放映页显示原因和“再试一次”，
  点“这页不懂”的那一页插队先备。
- **还没做**：清单 `deck` / `slide` 字段、教师端按页统计（谢文博）。
- **本机试跑**：`python student/workbench/workbench.py --course courses/llm-chatgpt --standin`，打开 `/deck`。
