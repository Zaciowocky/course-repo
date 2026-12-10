---
name: outline-designer
description: 根据已审核的完整知识库、授课对象与课时约束生成课程大纲候选，选择约 30 个核心知识点并划分课节，完整登记未选知识点。只写候选，教师签发后才修改正式 syllabus 与 session/core。
version: 0.2.0
license: Apache-2.0
metadata:
  owner: 邢家鑫
  contracts: [contracts/ids.yaml, contracts/knowledge.schema.json]
  tool: tools/generate_outline.py
---

# 大纲设计

## 什么时候用

完整知识点已经教师审核入库，需要针对具体授课对象组织一门可执行课程时。教材知识总库可以大于本课程范围；未被本课程选择的知识点必须保留。

## 输入

| 输入 | 来自 | 说明 |
|---|---|---|
| 完整知识库 | `course/knowledge/knowledge_points.yaml` | 只能引用已登记 ID，不得发明或改写知识点 |
| 授课对象 | 教师确认 | 年级、基础、已知先修等，如“大一零基础学生” |
| 课时约束 | 教师确认 | 课节数、每课分钟数 |
| 课程目标 | 教师确认 | 课程级 objectives |
| 选择规模 | 教师规划 | 默认约 30 个核心知识点，是软目标，不为凑数牺牲先修和认知负荷 |

## 步骤

1. 阅读知识点的标题、难度、目标、评价和先修关系，结合授课对象选择本课程子集。
2. 被选知识点的必要先修也必须选入，并排在它之前；不允许跨课节重复。
3. 恰好生成连续 `S01…SNN` 课节，每课写主题、时长、可衡量目标和知识子集。
4. 将每个未选知识点列入 `unassigned_knowledge_points`；不得从知识库删除，也不得同时出现在已选和未选中。
5. 机器复核课节数、未知/重复引用、完整去向、先修选入与顺序。发现内容问题回到知识提取修订，不在大纲里偷改。

## 输出（仅 candidates/<TASK>/）

- `outline-prompt.md`：大纲请求与完整决策上下文
- `outline-request.json`：教师约束，签发时复用
- `outline-draft.yaml`：课程与课节候选
- `outline-review.md`：已选/未选数量、逐课子集、机器自检和模型用量

## 双审核落点

第一次教师审核针对“提取是否完整、正确”；第二次针对“这门课教哪些、按什么顺序教”。只有第二次签发后，`approve_outline.py` 才写正式 `course/syllabus.yaml`，并给已选知识点分配 `session`、`core: true`；未选知识点保留为 `core: false` 且无 `session`。

## 边界

- **不修改知识点内容或删除未选知识点**。
- **不直接写正式课程**：签发失败或课程校验失败必须恢复修改前文件。
- **不生成课件、作业与考卷**：后续生成器只读取已签发课节的知识子集。
