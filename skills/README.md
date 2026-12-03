# 技能目录

技能采用开放的 Agent-Skills 格式：一个目录一个技能，入口是 `SKILL.md`（YAML frontmatter + Markdown 正文）。
这样写出的技能可以被任何认识该格式的运行环境加载，不绑定本仓库。

| 技能 | 用途 | 负责人 |
|---|---|---|
| `knowledge-extractor/` | 由课程资料与来源产出知识卡片：知识点、先修、误区编码、来源登记 | 邢家鑫 |
| `outline-designer/` | 由知识卡片产出课程大纲：课节划分、知识点排布、活动与评价要求 | 邢家鑫 |
| `course-material-generator/` | 由可信资料与课程规范生成一节课的 HTML 课件、实验与练习（综合技能，串起生产流程） | 邢家鑫 |
| `exercise-generator/` | 由知识点与误区编码产出练习、解析与易错点 | 邢家鑫 |

生产顺序：`knowledge-extractor` → `outline-designer` → `course-material-generator`（页面）／`exercise-generator`（练习）。

加载前置：`contracts/ids.yaml`、`contracts/knowledge.schema.json`、`contracts/manifest.schema.json`。
