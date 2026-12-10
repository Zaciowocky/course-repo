---
name: knowledge-extractor
description: 从 PDF 或带页码思维导图分章提取完整、细粒度的候选知识点，登记来源、先修、评价标准与误区，生成批次覆盖表。不限制数量，不分配课节或必修范围，不直接写正式课程。
version: 0.2.0
license: Apache-2.0
metadata:
  owner: 邢家鑫
  contracts: [contracts/ids.yaml, contracts/knowledge.schema.json]
  tool: tools/extract_knowledge_full.py
---

# 完整知识提取

## 什么时候用

教师提供 PDF 教材或带页码思维导图，要建立该教材的完整候选知识库时。这里建的是“教材知识总库”，不是某一门课最终只教的内容。

## 输入

| 输入 | 来自 | 说明 |
|---|---|---|
| 教材文件 | 教师提供 | PDF 或带 `[Pxx]` 页码的思维导图 HTML；扫描 PDF 先 OCR |
| 课程暂名与 ID 前缀 | 教师确认 | 仅用于提示词和临时 ID，不代表课程范围 |
| 分批参数 | 工具 | 默认每批约 18,000 字符；PDF 优先按一级书签，导图按顶层章节 |

## 步骤

1. 全文分批：PDF 不用抽样页；无书签时按连续全文页段拆分。导图保留全部枝叶文本。
2. 逐批提取全部可独立讲授、举例、检测的原子知识点，不设数量上下限，不把一章压成少数主题。
3. 每条记录定义、机制、条件、方法等适当粒度，以及可观察教学目标、验收标准、来源页码和常见误区。
4. 本阶段**不填写 session/core**，不替教师决定教什么；跨批先修在合并时映射，完全同名条目合并，疑似语义重复只提示、不擅自删除。
5. 输出每批覆盖表，标出空批次、章节、页段、教材字符数与候选数；覆盖表用于发现漏章，不宣称数学意义上的 100% 完整。
6. 教师同时看覆盖表和知识点草稿，可批准、修改、驳回；量大时先按批次处理覆盖与重复，再抽审高风险条目，但不能把“机器生成”当成已签发。

## 输出（仅 candidates/<TASK>/）

- `batches-plan.json`、`prompts/`、`batches/`：分批计划、提示词和可续跑结果
- `kp-draft.yaml`：统一重编号后的完整候选知识点
- `coverage.md`：教材来源覆盖表
- `possible-duplicates.yaml`：疑似语义重复提示
- `review-card.md`：知识点审阅卡与模型用量

## 执行

```bash
# 只报价和检查分批，不调模型
python tools/extract_knowledge_full.py 教材.pdf --course-name 课程暂名 --kp-prefix SUC --out candidates/TASK-XXX --dry-run

# 教师确认估算后才真实提取；失败可用 --resume 续跑
python tools/extract_knowledge_full.py 教材.pdf --course-name 课程暂名 --kp-prefix SUC --out candidates/TASK-XXX --resume
```

## 边界

- **不直接写正式课程**：教师签发后才运行 `approve_knowledge.py`。
- **不决定课节与必修范围**：后续由 `outline-designer` 提议，教师第二次签发。
- **不生成页面、作业与考卷**：那些技能只消费正式大纲中的课节知识子集。
- **模型记忆不作为来源**：每条结论必须能回查教材页码；无依据内容不得补入。
