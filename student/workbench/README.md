# 学生工作台

任务书 2.2 / 4.5：本地网页 + FastAPI 小后端，只监听 127.0.0.1，打开本地课件，按 `data-node-id` 插入 `_overlay/` 里的补充，把页面操作与作答记进本机 `learner.db`。

## 跑起来

```bash
cd student/workbench
pip install -r requirements.txt
python workbench.py            # http://127.0.0.1:18090
python workbench.py --demo     # 多三个演示按钮：插入样例、试插不合格的、清掉样例
python workbench.py --standin  # 用替身学伴（不连模型，只照模板出题、回答），把学伴相关的页面走一遍
python workbench.py --hermes D:/conda-envs/hermes/python.exe   # 用 Hermes 学伴（要先设环境变量 DEEPSEEK_API_KEY，见“学伴问答”）
python sync.py clone <课程仓库地址> <目录>   # 第一次：下载课程并切到最新的版本，之后 --course <目录>
```

| 选项 | 默认 | 说明 |
|---|---|---|
| `--course` | 本仓库根目录 | 课程包目录，只用其中的 `course/` 与 `materials/`，不改内容；是课程仓库的 clone 时可换到老师发布的新版本（见“课程同步”） |
| `--data` | `student/workbench/data` | 学生数据目录，补充存在 `_overlay/<课程>/<页面>/<OV-id>.json`，学习记录在 `learner.db`（第一次打开首页时建）；不进 git |
| `--port` | 18090 | 只监听 127.0.0.1 |
| `--hub` | 无 | 课程服务地址（如 `http://127.0.0.1:8000`）；不给就不能登录和上报，确认的报告先存在本机 |
| `--standin` | 关 | 替身学伴（`standin.py`）：出 warm-up 诊断题、复习变式题、更正验证题，写补充，回答提问、给提示；题干标着“替身出题”，回答标着“替身学伴” |
| `--hermes` | 无 | Hermes 环境的 python（装了 Hermes Agent v0.23.4 的那个）：工作台起学伴服务（`student/tutor/hermes_tutor.py`，127.0.0.1:18100），关工作台时一起关；学伴服务的输出在 `<data>/_hermes/tutor.log` |
| `--tutor` | 无 | 连已经起好的学伴服务（如 `http://127.0.0.1:18100`），不另起 |

## 文件

| 文件 | 内容 |
|---|---|
| `workbench.py` | 后端：送课件（末尾加两行脚本，磁盘上的文件不变）、管补充、记学习事件 |
| `review.py` | 错题回顾：到期错题请学伴出变式题，检查后给学生做，后端判对错并换盒 |
| `warmup.py` | warm-up 课前诊断分流：按画像定摸哪些先修，学伴出诊断题，后端判分后分流 |
| `generate.py` | 补充生成前后的把关：按画像定补什么、先查复用、学伴写完再核档位和检查器 |
| `rebind.py` | 课程改版后的再绑定：按迁移清单给补充定去留、画像标待复核，先备份、出错还原 |
| `static/overlay.js` | 插进课件页的脚本：按白名单重建 HTML、Shadow DOM 隔离、四种预置组件 |
| `static/events.js` | 插进课件页的第二个脚本：进页、离页、作答发给 `POST /api/events` |
| `home.py`、`static/index.html`、`static/index.js`、`static/home.css` | 首页：接着上次那一页（缩略图）、今天先做什么、整门课一页一格的进度和各章档位；`static/index.css` 是复习、记录、上报等内页的样式 |
| `static/review.*` | 今日复习页（`/review`）：开始一道 → 出变式题 → 交答案后看对错、讲解和下次复习时间 |
| `report.py` | 进度上报的报告：从 learner.db 算一节课的 report.v0.2，按档位裁剪、按契约校验，生成中文预览 |
| `outbox.py` | 上报的草稿与发件箱：确认后原样发，断网排队，开工作台时与每天 22:00 补报 |
| `account.py`、`hub.py` | 课程服务账号（学号 + 初始密码登录、首次改密、退出吊销）与收发 |
| `static/report.*` | 上报与我的数据页（`/report?session=S01`）：登录改密、选档位、预览确认、发件箱、导出 / 清空课程服务上的数据 |
| `static/warmup.*` | 课前 warm-up 页（`/warmup?session=S02`，目录页每个课节旁有入口）：做诊断题 → 看分流结果，补习时列出先看哪几页 |
| `ask.py`、`static/tutor.js`、`static/answer.js` | 学伴问答：课件页右下角“问学伴”，提问、提示四级、请学伴补一段讲解，回答用 SSE 推过来；`answer.js` 管回答的排版，放映页也用它 |
| `standin.py` | 替身学伴（`--standin`）：不连模型，照模板写，接口同真正的学伴 |
| `hermes.py` | Hermes 学伴（`--hermes`、`--tutor`）：把提问、提示、出题、写补充转发给学伴服务，回答一段段转给页面，学伴给的摘要写进问答记忆 |
| `records.py`、`static/me.*` | 我的记录（`/me`）：初问卷、学伴对各知识点的判断与更正、四类记忆的查看删除、导出 |

补充的格式与检查规则见 `contracts/overlay.schema.json`、`contracts/overlay-rules.yaml`；写入前和展示前都用 `overlay/check_overlay.py` 检查，不合格不写入、不展示。

## 学习事件

| 页面上发生的事 | 记成 | 说明 |
|---|---|---|
| 打开课件页 | `page_enter` | 从别的页跳回看过的页，另记一条 `revisit`（刷新不算） |
| 离开课件页 | `page_leave` | `duration_s` 只算页面在前台的时间，超过 3600 按 3600 记 |
| 课件判分后派发 `course:answer` | `answer` | `item_kind=check`；答对记 `done`；误区编码不在知识库里的记 `other` |
| 补充里的选择题交答案（`overlay.js` 派发 `wb:answer`） | `answer` | 页面只报补充 ID、题目指纹、选了第几个；对错、误区、`item_kind`、`is_transfer` 按磁盘上正在展示的那份补充判，知识点记补充讲的知识点（补先修时是先修） |

页面只给页面 ID、活动 ID、对错、误区编码和停留秒数，知识点、课节、课程版本由后端按 `materials/manifest.yaml` 补上。

判错的作答由工作台记进错题本（`add_mistake`，`judged_by=auto`）：课件题的题干快照取课件里写着该活动编号的那一节文字，正确答案引用记活动编号；补充里的题，题干快照是题干加各选项，正确答案引用记正确选项的文字。这两类题学伴不用再记；同一次作答重复记不会多算一次。

写入走 `student/learner`，与本地 MCP server 共用；`learner.db` 打不开时只是记不了，课件和补充照常。

## 生成补充

`POST /api/overlays/generate`，请求体 `{"page_id", "node_id"?, "reason"?, "kind"?}`。学伴只写 `title`、`blocks`、`sources`，其余外壳字段由工作台按画像定好：

| 这一页知识点的画像 | 结果 |
|---|---|
| 没作答，或待确认（有效证据不到 3 次等） | `diagnose`：不生成，只做诊断 |
| 有缺口，且直接先修也有缺口 | 补先修 `prerequisite_patch`，挂第一个挂点，讲先修知识点 |
| 有缺口 | 分步例题 `worked_example`，针对仍在出现、犯得最多的误区 |
| 初步掌握 / 可迁移 | 变式练习 `variant_practice` / 进阶任务 `transfer_task` |

- 要补的目标 = 该知识点的全部 objectives，必修知识点必须全部覆盖（检查器 coverage），不然不写入
- 生成前先按 `overlay-rules.yaml` 的复用键找现成的，找到就直接用，不再请学伴
- 学伴写完再按当前画像核一次档位（写的时候学生可能又做了题），再过检查器；任何一步不过都不写入，返回 422 `degrade_to_hint`
- `kind` 越过当前档位（如初步掌握要拓展阅读）降级为提示，并在日志里记一次越界
- `node_id` 不给时：补先修挂第一个挂点，其余挂最后一个
- 学伴还没接入时返回 503；测试里用替身（`tests/test_generate.py` 的 `stand_in`）

## 错题回顾

排期、每日上限（5 道）、换盒都在 `student/learner`（`list_due_reviews`、`record_review`），这里管出变式题和作答：

| 接口 | 做什么 |
|---|---|
| `GET /api/reviews` | 今天要复习的错题：知识点、误区、盒子、当天的变式题出好没有（不带题干快照） |
| `POST /api/reviews/{错题 ID}/variant` | 请学伴出变式题（brief 的 `task` 为 `variant`），检查通过才给；页面只拿到题干和打乱顺序的选项，不含答案 |
| `POST /api/reviews/{错题 ID}/answer` | `{"item_hash", "option"}`：后端判对错，记 `item_kind=review` 的作答，再 `record_review` 换盒；返回对错、正确选项、讲解（纯文字）和新的盒子 |

- 变式题的检查：选择题形状与受限 HTML 同补充里的选择题；`item_kind` 须是 `review`；恰好一个正确选项、`item_hash` 与内容一致；题目指纹不能是原题或以前出过的，题干不能照抄题干快照；原错题带误区时，要有一个错误选项对着这个误区
- 当天出好的题存在 `<data>/_review/<课程>/<错题 ID>.json`，刷新不重出；做过的题记进 `used`，以后不再出
- 学生答案（`student_answer`）不进给学伴的 brief

## warm-up 课前诊断分流

开始一个课节前用 1—3 道诊断题摸先修（任务书 2.2），按证据分流，结果写进课节画像 `lesson_state.warmup_result` / `warmup_branch`：

| 接口 | 做什么 |
|---|---|
| `GET /api/warmup/{课节}` | 当前状态：`new` 没开始 / `asking` 在做题（只给题干和打乱的选项）/ `done` 定好了去向 |
| `POST /api/warmup/{课节}/start` | 定要摸的先修，请学伴出题（brief 的 `task` 为 `diagnostic`，`context.trigger` 为 `warmup`）；做过了原样返回 |
| `POST /api/warmup/{课节}/answer` | `{"item_hash", "option"}`：后端判对错，记 `item_kind=diagnostic`、`session_id` 为这个课节的作答，判错进错题本；这一层做完就分流 |
| `POST /api/warmup/{课节}/skip` | 跳过，直接进核心 |

- 摸哪些：本课节知识点的先修里不属于本课节的。画像已确认有缺口的不考、直接补；已确认掌握且没有到期错题的不考；其余先考本课节必修知识点要用的（只给选修知识点用的排后面），再按“有到期错题 → 有效证据少”取前 3 个。有到期错题的，题目要对着那道错题的误区
- 诊断题的检查：同错题回顾的选择题检查，`item_kind` 须是 `diagnostic`，且至少一个错误选项标了知识库登记的误区；出不好题的知识点这次不考
- 分流：画像已确认有缺口，或做错且犯的登记误区以前就犯过 → `remedial` 插短补习；做错但证据只有这一次 → `diagnostic`，再出一道区分性诊断题（换角度、对着刚犯的误区），再错就补习、对了进核心、出不了题也补习；都做对 → `direct`；跳过 → `skipped`
- 插短补习：先看要补的知识点所在的页，看完回本课第一页；回哪里压进 `lesson_state.return_stack`，学生进到那一页时出栈
- 第一课节没有课外的先修，不出题，直接进核心
- 题目和正确答案只存在 `<data>/_warmup/<课程>/<课节>.json`

## 进度上报

任务书 2.2、4.4；契约 `contracts/report.schema.json`、`contracts/mcp-tools.yaml`。联调记录见 `docs/report-progress-link.md`。

- 账号：学号 + 初始密码登录，首次登录先改密，改之前不上报；本机 `<data>/_reports/account.json` 只存 token，不存密码，页面拿不到 token
- 档位：标准 / 最少 / 不上报，存在 learner.db 的基础画像（`report_tier`、`report_consent_at`）；默认不上报
- 报告：知识点的数字是这门课这个版本从头到现在累计的（课程服务每人每知识点只取最新一条）；只有统计数字，不带原文和精确时间
- 预览即所发：预览时存草稿 `drafts/<课节>.json`，确认时原样进 `outbox/`；发出去或课程服务说收过（DATA-409-01）→ `sent/`，拒收 → `rejected/`（记原因、不重发）
- 补报：连不上、没登录、过期、没改密、撤回授权时留在 `outbox/`；开工作台时、每天 22:00、页面上点“现在补报”时再发
- 我的数据：导出 / 清空自己在课程服务上的报告和求助记录（清空要二次确认，账号保留，本机记录不动）

## 课程改版后

任务书 2.2（跨版本再绑定）、4.1、4.5；契约 `contracts/migrations.schema.json`、`overlay-rules.yaml` 的 rebind 一节、`profile-rules.yaml` 的 `pending_when.kp_changed`。

- 什么时候做：开工作台时。迁移清单是老师随新版本附在课程包里的 `materials/migrations/<版本>.yaml`
- 补充：版本旧的逐份定去留——挂回（更新版本和指纹，照常展示）、复核（不展示，等学伴按新内容重写）、停用（不再展示）；节点挪了页就跟着挪
- 清单和指纹：清单说复核或停用就照办；说挂回、且从补充的版本到现在的清单一份不缺，就挂回；清单没写到或缺了一份，按指纹判，内容变了就复核；挂回的再过一遍写入前检查
- 复核做完：学伴在同一节点写了同一种类的新补充，旧的转停用
- 画像：清单写到的、或内容变了的知识点标“待复核”，档位不动，在新版本上答一次题后解除；待复核期间不生成补充，先做诊断
- 出错：先整体备份再改，出错全部还原；断电后下次启动先收拾再重做；出什么错都不挡住开工作台
- 记录：`<data>/_rebind/<课程>.jsonl`，只有 ID、版本、结论和原因；开工作台时在命令行打印一句结果
- 测试报告：`docs/overlay-rebind-test.md`（四类变更的合法与异常样例、恢复过程；`python student/acceptance/rebind_cases.py` 重跑）

## 课程同步

任务书 2.2（调用 `get_course_version`）、3.2 阶段②（学生端获取指定版本，学习中途内容不变）；开题报告 4.3.1；契约 `learner.sql` 的 `lesson_state.pinned_version`。代码在 `sync.py`。

- 课程包：课程仓库的一份 git clone，停在老师发布的某个版本 tag（如 `v0.3.0`）上
- 查：开工作台时查一次，首页打开时离上次超过 6 小时再查；登录了问课程服务，没登录或连不上就问课程仓库有哪些 tag
- 下载：比本机新就 `git fetch` 那个 tag，眼前的课件不变
- 学到一半：进过这一课节的页，这一课节各页的即学即测还没全部做对
- 换：没有学到一半的课节，下次开工作台自动换，也可以在首页点“现在换”；有的话首页提示学完再换，学生点“学到一半也现在换”才换，这几节课固定的版本（`pinned_version`）改成新版本
- 换完：按迁移清单再绑定（见上一节），首页和命令行显示结果
- 不动：课程包就是工作台所在的仓库（开发时的默认）、不是 git clone、里面有文件被改过；连不上、git 出错时这次不动，首页显示原因
- 记录：`<data>/_sync/<课程>.json`，最近查到的版本、下载好待换的版本、上一次换版本
- 接口：`GET /api/course`、`POST /api/course/check`、`POST /api/course/switch`（`{"confirm": true}` = 学到一半也换）

## 我的记录

任务书 2.2（学伴记忆可查看、导出、删除）、4.2（四个记忆库）、4.3（基础画像初问卷、学生更正、profile.json 快照）；契约 `learner.sql`、`profile-rules.yaml` 的 `corrections`。代码在 `records.py`，读写在 `student/learner`。

- 初问卷：学习目标、想学多深、节奏、每次能学几分钟、喜欢的讲法、几门先修课学过多少（0—3）；只改填了的，给空清掉
- 判断：每个知识点的四档、掌握度、常错的误区、待确认的原因；做题少于 3 次的写“还定不了档”
- 更正：“我其实没懂”当场采纳，掌握度压到 0.5 以下；“我其实会了”先标待确认，学伴出 1 道验证题（优先迁移题），后端判分，做对算一条证据照常判档，做错驳回、进错题本。没有学伴时“会了”回 503，不开更正。题目和答案只在后端：`<data>/_correction/<课程>/<知识点>.json`
- 记忆：错题本、问过的问题、讲法记录、每节课的小结，可以一条条删或整类删（点两次才删）；问过的问题可以只删原问题、留摘要
- 导出：`GET /api/me/export`，本机全部表存成一个 JSON 文件下载
- 快照：每次写 learner.db 后在同一目录写 `profile.json`（画像 + 各知识点状态 + 课节进度），先写临时文件再改名；写不成只记日志，不影响学习
- 接口：`GET /api/me`、`POST /api/me/profile`、`POST /api/me/forget`（`kind`，可选 `key`、`raw_only`）、`POST /api/me/corrections`（`kp_id`、`direction`、可选 `reason`）、`POST /api/me/corrections/{kp}/probe`（上次没出成时再出）、`POST /api/me/corrections/{kp}/answer`

## 学伴问答

任务书 2.2（提示四级、误区假设提取；工作台与学伴之间本地 HTTP + JSON，SSE 流式回答）、4.2（问答记忆、讲法记忆）；契约 `context.schema.json`、`state-gate.yaml`、`events.schema.json` 的 hint_level。代码在 `ask.py`，面板在 `static/tutor.js`（注入每一页课件）。

- 提问：学生原话和上下文包（课程版本、知识点、页面、这一页的即学即测、最近 5 次作答、提示层级）一起交给学伴，上下文包里没有原话；记一条 `ask`（纠结信号，不拉低掌握度）
- 提示四级：1 定位、2 概念、3 步骤、4 答案讲解，每点一次升一级，记一条 `hint`；有缺口的知识点给到第 3 级后，这一页的题连续做错两次才给第 4 级
- 做题：课件作答事件带上作答前用到的最高提示级别，做对算“提示后做对”，做对后提示层级归零
- 回答完：学伴写问答记忆和讲法记忆，工作台把学生原话补写进 `question_raw`（只在本机）；学伴猜的误区只认这个知识点登记过的，别的记 `other`；学生可以给这次的讲法点“有用 / 没用”
- 补一段讲解：调 `POST /api/overlays/generate`（触发原因 `ask`），照“生成补充”一节的规矩判能不能补
- 学伴：`create_app(chat=...)`，`chat(message, context, tools, course)` 吐 `{"type": "delta", "text"}`，最后 `{"type": "done", "qa_id", "misconception", "strategy"}`；`tools` 只有本地 MCP 的 14 个工具
- 接口：`GET /api/ask/{page}`（现在第几级）、`POST /api/ask`（`page_id` 加 `message` 或 `hint: true`，回 `text/event-stream`：start / delta / done / error）、`POST /api/ask/rate`

### 接 Hermes 学伴

Hermes 要 Python 3.14，和工作台不在一个环境，所以按技术规格的备选办法：学伴服务（`student/tutor/hermes_tutor.py`）在 Hermes 环境里常驻，工作台用本地 HTTP 转发、SSE 收回答，接口不变。

1. 密钥：DeepSeek 平台建一个 API 密钥，设成当前 Windows 账号的环境变量（不写进任何文件；设完要新开 PowerShell 窗口才读得到）：
   `[Environment]::SetEnvironmentVariable("DEEPSEEK_API_KEY", "<密钥>", "User")`
2. 启动：`python workbench.py --hermes D:/conda-envs/hermes/python.exe`；第一次回答要等 Hermes 加载（十秒左右）
3. 换模型：学伴服务的 `--model`、`--base-url`、`--key-env`（默认 `deepseek-chat`、`https://api.deepseek.com/v1`、`DEEPSEEK_API_KEY`），这时手动起学伴服务再用 `--tutor` 连
4. 自检（不要密钥，假模型）：`D:/conda-envs/hermes/python.exe student/tutor/check_tutor.py`——流式回答、摘要和误区假设、提示带级别、出题、发给模型的内容里没有本机用户名和路径

学伴服务只监听 127.0.0.1；Hermes 不给任何工具、不用它自带的长期记忆和工作目录文件，学伴记忆都在 learner.db，由工作台用本地 MCP 的工具写；Hermes 附进系统提示的本机信息（用户名、目录、Python 版本）在学伴服务里换成空；日志只记 WARNING 以上。
发给模型的：学生原话、上下文包、这个知识点的标题、教学目标、登记的误区、这一页即学即测的题目；答案要点（课件折叠在 `<details>` 里的“答案要点与解析”）到第 4 级“答案讲解”才发，之前学伴拿不到答案。
学伴出的题，错误选项上不是这个知识点登记过的误区编码由工作台去掉（学生选它记 other）。

## 实验与报告

- 实验数据与个性化对齐报告（结题材料）：`docs/personalization-alignment-report.md`——补充对不对得上、画像判得准不准、warm-up 分流对不对；`python student/acceptance/alignment.py`、`python student/acceptance/profile_trials.py` 重跑

## 还没做

- Hermes 学伴的回答质量：提示有没有越级、误区猜得准不准，要用真模型多问几轮看；现在只用假模型测了链路
- 课件的作答事件：只有 PG-S02-001 判分后派发 `course:answer`（`tools/page_skeleton.md`），其余 7 页的即学即测记不下来，学过这些页的课节算不成学完，换版本只能学生确认
