# 工具

| 脚本 | 用途 |
|---|---|
| `check_course.py` | 课程结构校验，CI 与本地共用 |
| `build_manifest.py` | 扫描 materials/ 反向生成 manifest.yaml，防止页面与清单漂移 |
| `make_prompt.py` | 由任务单 + 知识库 + 骨架规范组装课件生成简报 |
| `generate_page.py` | 调模型 API 按简报生成课件页面，静态自检 + 仓库质检通过才落盘 |
| `page_skeleton.md` | 课件页面骨架规范（生成器的格式硬约束，提炼自现有 8 页） |
| （后续）`build.py` | 由 materials/ 生成可分发课程包 |

## 课件生成流水线（任务单 → 页面）

```bash
python tools/make_prompt.py --task task.yaml --out brief.md   # 1. 组装生成简报
export COURSE_GEN_BASE_URL=...   # OpenAI 兼容地址（官方/中转站均可）
export COURSE_GEN_API_KEY=...    # 只走环境变量，永不进 git
export COURSE_GEN_MODEL=...      # 如 deepseek-chat / gpt-6-astra
export COURSE_GEN_PROXY=...      # 可选，如 http://127.0.0.1:7897
python tools/generate_page.py --brief brief.md                # 2. 生成 + 质检落盘
python tools/generate_page.py --brief brief.md --dry-run      #   只演练不入库
```

安全线：缺来源的知识点直接停工；key 只读环境变量；静态自检（骨架规范、节点撞号、
外部依赖禁令）或仓库级质检（build_manifest + check_course）不过 → 产出自动删除。
每次生成输出留痕记录（模型、用量、简报哈希），贴进 PR 描述即可。
