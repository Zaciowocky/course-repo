"""本地 MCP server（任务书 4.5「画像与记忆接入」）：把 local-mcp-tools.yaml 里学伴能用的工具经 stdio 交给学伴。

学伴（Hermes）以子进程启动本程序，不开网络端口。stdin / stdout 上一行一条 JSON-RPC 2.0 消息（MCP 的 stdio 传输），
stdout 只写协议消息，出错信息写 stderr。数据在 <data>/learner.db，读写都经 store.Learner，与工作台后端共用。

    python student/learner/server.py --course <课程包目录> --data <学生数据目录>
"""
import argparse
import json
import pathlib
import sys
import traceback

if __package__ in (None, ""):          # 按文件直接运行：搜索路径从 student/learner 换成 student/，免得本目录的 profile.py 顶掉标准库
    sys.path[0] = str(pathlib.Path(__file__).resolve().parents[1])

import yaml  # noqa: E402

from learner.knowledge import load_knowledge  # noqa: E402
from learner.store import CONTRACTS, EVENT_SCHEMA, TOOLS, Learner, LocalError  # noqa: E402

REPO = pathlib.Path(__file__).resolve().parents[2]
SPEC = yaml.safe_load((CONTRACTS / "local-mcp-tools.yaml").read_text(encoding="utf8"))
PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")     # 支持的 MCP 版本，新的在前
STRUCTURED_SINCE = "2025-06-18"                                           # 从这一版起结果可带 structuredContent
DRAFT7 = "http://json-schema.org/draft-07/schema#"
INSTRUCTIONS = ("学生本机的学习画像与学伴记忆，数据只在学生电脑上。"
                "知识点、页面、活动、误区都用课程里的 ID；返回里没有学生写的原文。")


def tool_list():
    """MCP 的 tools/list：只给 callers 含 tutor 的工具，inputSchema 原样取自契约（record_event 为 events.schema.json）。"""
    tools = []
    for name, t in TOOLS.items():
        if "tutor" not in t["callers"]:
            continue
        schema = EVENT_SCHEMA if name == "record_event" else t["input"]
        tools.append({
            "name": name,
            "description": "；".join([t["when"], *t.get("effects", [])]),
            "inputSchema": {"$schema": DRAFT7, **schema},              # 契约是 draft-07；MCP 不写时默认按 2020-12 理解
            "annotations": {"readOnlyHint": not t.get("writes")},
        })
    return tools


class Server:
    def __init__(self, course_dir, data_dir):
        self.protocol = PROTOCOLS[-1]
        self.tools = {t["name"]: t for t in tool_list()}
        self.learner, self.broken = None, None
        try:
            pathlib.Path(data_dir).mkdir(parents=True, exist_ok=True)
            self.learner = Learner(pathlib.Path(data_dir) / "learner.db", load_knowledge(course_dir))
        except LocalError as e:                     # 库不能用：照常握手、列工具，每次调用都报这个错
            self.broken = e

    def close(self):
        if self.learner:
            self.learner.close()

    # ---------- JSON-RPC ----------
    def handle(self, msg):
        """处理一条消息，返回要回的消息；通知和客户端发来的回复返回 None。"""
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
            return error(msg.get("id") if isinstance(msg, dict) else None, -32600, "不是 JSON-RPC 2.0 消息")
        if "method" not in msg:
            return None                             # 客户端的回复；本 server 不发请求，不用理
        if "id" not in msg:
            return None                             # 通知（notifications/initialized 等）不回
        rid, method, params = msg["id"], msg["method"], msg.get("params") or {}
        if not isinstance(params, dict):
            return error(rid, -32602, "params 应为对象")
        if method == "initialize":
            return result(rid, self.initialize(params))
        if method == "ping":
            return result(rid, {})
        if method == "tools/list":
            return result(rid, {"tools": list(self.tools.values())})
        if method == "tools/call":
            name, args = params.get("name"), params.get("arguments", {})
            if name not in self.tools:
                return error(rid, -32602, f"没有这个工具：{name}")
            try:
                return result(rid, self.call(name, args))
            except Exception:                       # 程序自己的错，不是输入的错
                traceback.print_exc(file=sys.stderr)
                return error(rid, -32603, "工具内部出错，详情见 server 的 stderr")
        return error(rid, -32601, f"不支持的方法：{method}")

    def initialize(self, params):
        asked = params.get("protocolVersion")
        self.protocol = asked if asked in PROTOCOLS else PROTOCOLS[0]
        return {"protocolVersion": self.protocol, "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": SPEC["server"]["name"], "version": SPEC["version"]}, "instructions": INSTRUCTIONS}

    def call(self, name, args):
        """调工具；失败时结果标 isError，内容为 {"code", "message"}（local-mcp-tools.yaml 的 server.result）。"""
        try:
            if self.broken:
                raise self.broken
            if not isinstance(args, dict):
                raise LocalError("LOCAL-422-01", "arguments 应为对象")
            out = self.learner.record_event(args) if name == "record_event" else getattr(self.learner, name)(**args)
        except LocalError as e:
            return {"content": [text({"code": e.code, "message": e.message})], "isError": True}
        reply = {"content": [text(out)], "isError": False}
        if self.protocol >= STRUCTURED_SINCE:
            reply["structuredContent"] = out
        return reply

    def serve(self, stdin, stdout):
        """一行一条消息，读到 stdin 关闭为止。"""
        for raw in stdin:
            if not raw.strip():
                continue
            try:
                msg = json.loads(raw)
            except ValueError:
                reply = error(None, -32700, "不是 JSON")
            else:
                reply = self.handle(msg)
            if reply is not None:
                stdout.write(json.dumps(reply, ensure_ascii=False).encode("utf8") + b"\n")
                stdout.flush()


def text(obj):
    return {"type": "text", "text": json.dumps(obj, ensure_ascii=False)}


def result(rid, value):
    return {"jsonrpc": "2.0", "id": rid, "result": value}


def error(rid, code, message):
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}}


def main(argv=None):
    parser = argparse.ArgumentParser(description="学伴用的本地 MCP server（stdio）")
    parser.add_argument("--course", default=REPO, help="课程包目录，读其中的知识点")
    parser.add_argument("--data", default=REPO / "student/workbench/data", help="学生数据目录，与工作台的 --data 相同")
    args = parser.parse_args(argv)
    server = Server(args.course, args.data)
    try:
        server.serve(sys.stdin.buffer, sys.stdout.buffer)
    finally:
        server.close()


if __name__ == "__main__":
    main()
