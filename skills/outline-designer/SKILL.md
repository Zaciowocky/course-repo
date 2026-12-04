---
name: outline-designer
description: 依据已提取的知识卡片与教学目标设计课程大纲：课节划分、知识点排布、活动与评价要求，产出 syllabus.yaml 增量。课程范围与评价要求由教师确认。
version: 0.1.0
license: Apache-2.0
metadata:
  owner: 邢家鑫
  contracts: [contracts/ids.yaml, contracts/knowledge.schema.json]
---

# 大纲设计

## 什么时候用

知识卡片已就绪，需要把一门课（或一个单元）组织成课节序列时。

## 输入

| 输入 | 来自 | 说明 |
|---|---|---|
| 知识卡片 | `course/knowledge/knowledge_points.yaml` | 只使用已登记的知识点 |
| 教学目标 | 教师确认 | 课程级 objectives |
| 课时约束 | 教师确认 | 每课节的知识点数与总时长 |

## 步骤

1. 按先修关系拓扑排序知识点，必修优先排入主线课节。
2. 划分课节：每课节 3—5 个知识点，难度递进；挑战级知识点不放在第一节。
3. 为每课节写标题与知识点清单，分配课节 ID（`S<两位序号>`，只增不改）。
4. 填写课程级 objectives 与 scope（include/exclude 与教师确认一致）。
5. 检查认知负荷：同一课节内不堆叠多个高难知识点；发现排布两难时登记待复核项交教师裁决。

## 输出

- `course/syllabus.yaml` 增量（course 元信息 + sessions 列表）
- 课节—知识点映射说明（供课件生成 Skill 使用）

## 检查（提交前必须全过）

- `python tools/check_course.py` 通过：课节引用的知识点全部存在、无重复
- 每个必修知识点恰好归属一个课节；课节内顺序不违反先修关系

## 边界

- **不修改知识点内容**：发现卡片问题回到知识提取 Skill 修订。
- **不决定评价要求的宽严**：评价标准由教师确认，本 Skill 只负责落到结构上。
