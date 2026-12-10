---
name: course-creator
description: 开新课五阶段总控：教材完整细粒度提取、教师审核知识点、按对象生成大纲、教师签发大纲、按课节子集生成材料。两道人工红线与付费确认均不可跳过。
version: 0.2.0
license: Apache-2.0
metadata:
  owner: spongeok
  contracts: [contracts/ids.yaml, contracts/knowledge.schema.json, contracts/manifest.schema.json]
  tool: tools/new_course.py
---

# 开新课总控

## 什么时候用

教师拿来 PDF 教材或带页码思维导图，要从完整知识总库开一门面向特定学生的课程。单页课件使用 `course-material-generator`；本技能负责整门课的编排和审核边界。

## 五阶段流水线

```text
PDF/思维导图
   │ prepare（分批提取，不限知识点数量）
   ▼
完整候选知识点 + 覆盖表 ──⏸ 红线1：教师审核知识点
   │ approve（只入库，不排课）
   ▼
正式完整知识库
   │ outline（授课对象 + 课时 + 约30个知识点的规划目标）
   ▼
课程大纲候选 + 未选知识点清单 ──⏸ 红线2：教师审核大纲
   │ approve-outline（分配 session/core，失败回滚）
   ▼
正式课节知识子集
   │ generate（先报价，--yes 才调模型）
   ▼
逐课课件；作业/考卷生成器同样读取该课节子集
```

### 1. prepare

```bash
python tools/new_course.py prepare --source 教材.pdf --course-name 成功定律 --kp-prefix SUC --dry-run
# 去掉 --dry-run 才会真实调用；中断后加 --resume
```

`--mindmap` 保留为 `--source` 的兼容别名。只写 `candidates/TASK-XXXX-NNN/`，输出覆盖表、完整草稿、重复提示和审阅卡。先展示批次与 token 估算，未经教师确认不得真实提取。

### 2. approve

```bash
python tools/new_course.py approve --root courses/<课程目录> \
  --task-dir candidates/TASK-XXXX-NNN --course-id SUC \
  --course-name 正式课程名 --src-title 教材名
```

教师签发完整知识点后才入库。`syllabus.yaml` 初始 `sessions: []`；不再机械生成“第 N 讲”，也不提前决定 core。

### 3. outline

```bash
python tools/new_course.py outline --root courses/<课程目录> \
  --task-dir candidates/TASK-XXXX-NNN \
  --audience "大一零基础学生" --sessions 10 --minutes 45 --target-kps 30 --dry-run
```

`--target-kps 30` 是规划目标，不是硬凑数量。去掉 `--dry-run` 才调用一次模型。候选必须登记所有未选知识点，不能漏去向、重复引用或违反先修。

### 4. approve-outline

```bash
python tools/new_course.py approve-outline --root courses/<课程目录> --task-dir candidates/TASK-XXXX-NNN
```

重新校验后写正式大纲和知识点归属，再重建 manifest、运行全量校验；失败恢复原文件。未选知识点仍留在总库，可供拓展或其他课程使用。

### 5. generate

```bash
python tools/new_course.py generate --root courses/<课程目录> --session S01        # 只看计划
python tools/new_course.py generate --root courses/<课程目录> --session S01 --yes  # 真跑
```

只生成本课节知识点子集。已有页面自动跳过，一页失败立即停，修复后可续跑。作业和考卷沿用正式 syllabus 的同一子集，不回读被丢弃的候选草稿。

## 铁律

1. **两道人工审核不可合并或跳过**：先审知识正确与覆盖，再审课程选择与顺序。
2. **先报价再花钱**：prepare、outline 和 generate 都有 dry-run/计划模式；实际用量以 API usage 为准。
3. **总库不等于课程范围**：未选知识点保留，不伪装成已删除。
4. **留痕与密钥安全**：任务目录保留候选和审阅卡；模型配置只走 `COURSE_GEN_*` 环境变量，密钥不进仓库或聊天。
