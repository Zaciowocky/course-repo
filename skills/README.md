# 技能目录

技能采用开放的 Agent-Skills 格式：一个目录一个技能，入口是 `SKILL.md`（YAML frontmatter + Markdown 正文）。
这样写出的技能可以被任何认识该格式的运行环境加载，不绑定本仓库。

| 技能 | 用途 | 负责人 |
|---|---|---|
| `course-creator/` | 开新课总控：教材 → 知识点提取 → 教师审核 → 入库 → 逐页生成课件（三阶段流水线） | 谢文博 |
| `knowledge-extractor/` | 由课程资料与来源产出知识卡片：知识点、先修、误区编码、来源登记 | 邢家鑫 |
| `outline-designer/` | 由知识卡片产出课程大纲：课节划分、知识点排布、活动与评价要求 | 邢家鑫 |
| `course-material-generator/` | 由可信资料与课程规范生成一节课的 HTML 课件、实验与练习（综合技能，串起生产流程） | 邢家鑫 |
| `courseware-style/` | 课件页统一视觉风格：浅蓝网格、蓝红强调、静态放映讲义组件；`generate_page` 自动注入 | spongeok |
| `teacher-copilot/` | 企业微信教师副驾：查班级、起草求助回复、准备发布与周报；只辅助，不替教师签发/合并 | spongeok |
| `exercise-generator/` | 由知识点与误区编码产出练习、解析与易错点 | 邢家鑫 |

生产顺序：`knowledge-extractor` → `outline-designer` → `course-material-generator`（单页课件）／`exercise-generator`（练习）；整门课放映课件由 `new_course.py generate-deck` 产出（教师端“生成材料”页的“放映课件（整门课）”卡片，使用 `tools/templates/deck.html`）。
`course-creator` 把这几步串成一条命令，供老师开新课用；`courseware-style` 由 `course-material-generator` 引用，`tools/generate_page.py` 会自动注入。

加载前置：`contracts/ids.yaml`、`contracts/knowledge.schema.json`、`contracts/manifest.schema.json`。

## Skill 迭代规则

依据开题报告 §2.3 与研究方法 §2：保留 Skill 版本与生成日志，分析失败与返工原因，据此调整 Skill。

1. **版本规则**（frontmatter `version`，语义化）：
   - 输入 / 输出 / 边界发生变化 → 升 **major**（如 0.1.0 → 1.0.0）
   - 内部步骤、检查项变化 → 升 **minor**
   - 措辞、示例修正 → 升 **patch**
2. **失败与返工必须留痕**：制作失败、教师返工时，在任务单或 PR 里写明原因；每条原因要么变成 Skill 的修改，要么明确记录"不改的理由"。
3. **影响面评估**：Skill 升 major/minor 后，用任务单的 `trace` 字段反查哪些页面由旧版本生产，列入重审候选；不重做无依据，全重做也不允许。
4. **变更记录**：每个 Skill 目录下维护 `CHANGELOG.md`，记录版本、改动、动机（关联的任务单或 PR）；改动走 PR，由 `skills/` 的 CODEOWNERS 审。
