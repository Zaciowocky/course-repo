---
name: knowledge-extractor
description: 从教师确认的课程资料与来源中提取知识卡片，登记知识点、先修关系、评价标准与常见误区，产出 knowledge_points.yaml 与 sources.yaml 的增量。不判断课程范围，不生成页面。
version: 0.1.0
license: Apache-2.0
metadata:
  owner: 邢家鑫
  contracts: [contracts/ids.yaml, contracts/knowledge.schema.json]
---

# 知识提取

## 什么时候用

教师已圈定课程范围与可信来源，需要把资料结构化为知识卡片时。

## 输入

| 输入 | 来自 | 说明 |
|---|---|---|
| 课程范围 | 教师确认 | include / exclude 边界，不得逾越 |
| 来源清单 | 教师指定 + 权威核验 | 每条来源先登记 `sources.yaml` 再使用 |
| 已有知识库 | `course/knowledge/` | 新知识点不得与已有 ID 冲突 |

## 步骤

1. 逐条登记来源：`sources.yaml` 增条目，写明层级（指定/权威/动态）、定位、获取时间、适用范围；`notes/` 留核验笔记。
2. 提取知识卡片：每个知识点给出标题、课节归属、先修、难度、教学目标（可观测行为）、评价标准。
3. 登记常见误区：每知识点 2—3 条，编码 `MIS-<课程>-<KP序号>-<两位序号>`，供学伴判错与班级统计。
4. 标注必学程度（core）：必修知识点是覆盖率的计算基数，宁少勿滥。
5. 拿不准的地方不擅自决定：登记为待复核项（类型：来源冲突/无依据/超出范围/判定存疑），交教师裁决。

## 输出

- `course/knowledge/knowledge_points.yaml` 增量（字段符合 `contracts/knowledge.schema.json`）
- `course/knowledge/sources.yaml` 增量与 `notes/` 核验笔记
- 待复核项清单（如有）

## 检查（提交前必须全过）

- `python tools/check_course.py` 通过：ID 规范、先修无环、无悬空引用
- 每个知识点至少一条来源；误区编码无重复
- 先修只能引用已存在的知识点，不造成课程外的依赖

## 边界

- **不判断课程范围**：教什么、不教什么由教师确认。
- **不生成页面与练习**：那是课件生成与练习生成 Skill 的事。
- **模型参数记忆不作为来源**：每条结论必须落到已登记的 `SRC-*`。
