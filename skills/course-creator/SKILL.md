---
name: course-creator
description: 开新课总控——把"教材 → 知识点提取 → 教师审核 → 入库 → 逐页生成课件"串成一条三阶段流水线。当教师拿来一本新教材（思维导图/PDF）要开一门新课时使用。知识点审核是教师的人工红线，智能体绝不跳过。
version: 0.1.0
license: Apache-2.0
metadata:
  owner: spongeok
  contracts: [contracts/ids.yaml, contracts/knowledge.schema.json, contracts/manifest.schema.json]
  tool: tools/new_course.py
---

# 开新课总控

## 什么时候用

教师拿来一本新教材（带页码的思维导图 HTML，或已提取的文本）说"我要开一门新课"。
单页课件的生成用 `course-material-generator`；本技能管的是**从零到整门课**的编排。

## 流水线（三阶段，严格按序，两道停止线）

```text
教材 ──prepare──▶ 候选知识点+审阅卡 ──⏸ 红线1：教师人工审核
                                             │ 签发
                     入库+校验 ◀──approve──┘
                          │
                          ▼
                     生成计划+token 估算 ──⏸ 红线2：教师确认花费
                                             │ --yes
                          ┌──────────────────┘
                          ▼
                     generate 逐页生成（失败即停，可续跑）
```

### 阶段 1：prepare（调一次模型，随后必停）

```bash
python tools/new_course.py prepare --mindmap 导图.html --course-name 成功定律 --kp-prefix SUC
```

- 产出只写 `candidates/TASK-XXXX-NNN/`（审阅卡 + 草稿），绝不碰正式知识库。
- 跑完把**审阅卡路径**交给教师，等待 批准/修改/驳回；不得替教师做决定。

### 阶段 2：approve（不调模型）

```bash
python tools/new_course.py approve --root courses/<课程目录> \
    --task-dir candidates/TASK-XXXX-NNN --course-id SUC \
    --course-name 正式课程名 --src-title 教材名
```

- 教师签发后才执行；自动完成 合并入库 → 清单重建 → 全量校验。
- 打印逐页生成计划与 token 估算后停下，把花费知情权交给教师。

### 阶段 3：generate（每页都调模型）

```bash
python tools/new_course.py generate --root courses/<课程目录> --session S01         # 只看计划
python tools/new_course.py generate --root courses/<课程目录> --session S01 --yes   # 真跑
```

- 不加 `--yes` 只展示计划，绝不调模型——先用它向教师报价。
- 已有页面的知识点自动跳过（幂等续跑）；一页失败立即停工，修好后重跑同命令。
- 整节生成完毕自动跑全量校验。

## 铁律

1. **两道停止线不可逾越**：审阅卡未签发不进库；计划未确认不调模型。
2. 任务号自动生成（`TASK-<年>-<序号>`）， candidates/ 下的审阅卡永久留痕。
3. 生成失败不遮掩：报出失败的知识点与已完成的页数，等教师指示。
4. 模型配置只走环境变量 `COURSE_GEN_*`，密钥永不进仓库、不进聊天。
