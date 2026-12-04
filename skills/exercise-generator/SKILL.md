---
name: exercise-generator
description: 依据知识点与其登记的常见误区生成课堂练习与解析，产出页面即学即测（ACT）或独立练习材料。不产出正式考题——正式考题属私有题库，不在本技能范围。
version: 0.1.0
license: Apache-2.0
metadata:
  owner: 邢家鑫
  contracts: [contracts/ids.yaml, contracts/knowledge.schema.json]
---

# 练习生成

## 什么时候用

课件页面需要即学即测，或教师要求针对某知识点子集出形成性练习时。

## 输入

| 输入 | 来自 | 说明 |
|---|---|---|
| 知识点子集 | 任务单 scope | 只从 `knowledge_points.yaml` 选 |
| 误区编码 | 该知识点的 misconceptions | 错误选项应对齐误区，便于学伴判错 |
| 难度 | 任务单 | 不超过知识点的 difficulty |

## 步骤

1. 每题先写考察目标（对齐该 KP 的 objectives），再写题干。
2. 选择题错误选项逐一对应登记的误区编码（`MIS-*`），解析中写明"选 X 对应误区 …"。
3. 每题给出答案要点与解析；数值与代码题给出可机器验证的验证方式。
4. 题目 ID 用活动 ID 规范 `ACT-S<课节>-<序号>`；独立练习材料放 `materials/S<课节>/`。
5. 覆盖要求：每个必修知识点至少 1 题；迁移题单独标注，供画像"可迁移"判定使用。

## 输出

- 页面内即学即测区块，或独立练习页面（同样带头注释与 data-node-id）
- 每题：ACT ID、知识点 ID、答案、解析、对齐的误区编码

## 检查（提交前必须全过）

- `python tools/build_manifest.py` 与 `python tools/check_pages.py` 通过
- 每题可回查：答案依据能落到该 KP 登记的 `SRC-*`
- 题面无外部资源依赖；交互可重置

## 边界

- **不产出正式考题与评分规则**：那属私有题库仓库，本技能不可见也不可写。
- **不超纲出题**：考察目标不得超出该知识点的 objectives。
