# 工具

| 脚本 | 用途 |
|---|---|
| `check_course.py` | 课程结构校验，CI 与本地共用 |
| `build_manifest.py` | 扫描 materials/ 反向生成 manifest.yaml，防止页面与清单漂移 |
| `watch_sources.py` | 来源监测（手动触发）：检查动态来源是否有新版本，输出候选更新清单；只提建议不改课程 |
| `weekly_report_demo.py` | 班级周报样例生成器：模拟数据灌入 course-mcp 后调 get_class_view，渲染周报 Markdown 并映射到课件页面 |
| （后续）`build.py` | 由 materials/ 生成可分发课程包 |
| （后续）`make_prompt.py` | 由知识点生成 Codex 制作简报 |

## 来源监测用法

```bash
python tools/watch_sources.py             # 联网检查，并把指纹写入监测基线
python tools/watch_sources.py --dry-run   # 只出报告，不更新基线
python tools/watch_sources.py --offline   # 不联网，只列出监测范围（CI/演示用）
```

监测基线保存在 `course/knowledge/source-watch-state.json`（入库共享，团队共用同一份"上次见到"的状态）。
脚本只输出候选清单，任何课程改动都需教师审核后另行提交 PR。定时版（第 15 周）在此基础上加 cron 触发即可。

## 班级周报样例

```bash
python tools/weekly_report_demo.py            # 生成 docs/weekly-report-sample.md
python tools/weekly_report_demo.py --out 任意路径.md
```

脚本在临时数据库里灌入 8 名模拟学生的 report.v0.2 报文（含触发三类标记、内容缺口、
小样本抑制的设定），只写周报文档，不改课程文件。
