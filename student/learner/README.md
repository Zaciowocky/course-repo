# 学习画像与学伴记忆

任务书 2.2、4.2—4.5：学生本机 `learner.db` 的读写，以及交给学伴的本地 MCP server。契约见 `contracts/learner.sql`、`contracts/profile-rules.yaml`、`contracts/local-mcp-tools.yaml`。

| 文件 | 内容 |
|---|---|
| `knowledge.py` | 读课程包里的知识点，算知识点指纹 `kp_rev` |
| `profile.py` | 画像计算（掌握概率、四档、纠结信号、误区、遗忘），只算不读写 |
| `store.py` | `learner.db` 的读写，函数名与工具名一致；工作台后端与 MCP server 共用 |
| `server.py` | 本地 MCP server（stdio），把学伴能用的工具交给学伴 |

## 本地 MCP server

```bash
python student/learner/server.py --course <课程包目录> --data <学生数据目录>
```

| 选项 | 默认 | 说明 |
|---|---|---|
| `--course` | 本仓库根目录 | 读其中的 `course/knowledge/knowledge_points.yaml` |
| `--data` | `student/workbench/data` | 与工作台的 `--data` 相同，两边读写同一个 `learner.db`；写操作排队，不会互相覆盖 |

- 由学伴以子进程启动，不开网络端口；stdin / stdout 上一行一条 JSON-RPC 2.0 消息，出错信息只写 stderr
- 支持 MCP 协议 2024-11-05、2025-03-26、2025-06-18、2025-11-25；2025-06-18 起结果另带 `structuredContent`
- `tools/list` 给出契约里 callers 含 `tutor` 的工具（现为 14 个），`inputSchema` 原样取自契约（`record_event` 为 `events.schema.json`），不写数据的工具标 `readOnlyHint`
- 工具失败时结果标 `isError`，内容为 `{"code", "message"}`，错误码见契约的 `errors`；`learner.db` 版本不对时照常握手、列工具，每次调用都返回 `LOCAL-412-01`
- 运行环境要有 `pyyaml`、`jsonschema`（与工作台相同）

### 接到 Hermes

写在 `HERMES_HOME/config.yaml`（`HERMES_HOME` 指向工作台自己的数据目录，见 `docs/hermes-inproc-verification.md`）：

```yaml
mcp_servers:
  learner:
    command: <装了 pyyaml、jsonschema 的 python>      # Hermes 自己的 3.14 环境没有 pyyaml
    args: ["<仓库>/student/learner/server.py", "--course", "<课程包目录>", "--data", "<学生数据目录>"]
tools:
  tool_search:
    enabled: "off"        # 不关的话，MCP 工具会藏到 tool_search 后面，模型只看到 3 个中转工具
logging:
  level: WARNING
```

建 `AIAgent` 时传 `enabled_toolsets=["mcp-learner"]`，模型看到的就只有这 14 个 `mcp__learner__*` 工具。12-04 用 Hermes v0.23.4（mcp SDK 2.3.0）实测：登记 14 个，调用与出错结果正常；工作台作答后学伴查到画像变化见 `student/workbench/tests/test_mcp_link.py`。
