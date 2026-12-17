"""学伴服务自检：不用密钥，起一个假的模型服务（OpenAI 兼容），让 hermes_tutor 经 Hermes 去调它，查这几件事：
回答流式回来、提问后有摘要和误区假设、出题拿得到 JSON、格式不对时带上问题重写、发给模型的内容里没有本机用户名和路径。

    <Hermes 环境的 python> student/tutor/check_tutor.py
"""
import getpass
import json
import os
import pathlib
import sys
import tempfile
import threading
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hermes_tutor as ht  # noqa: E402

SEEN = []                     # 假模型收到的每个请求的全部文字
ANSWER = "把最相关的片段放在开头或结尾，别全塞进去。"
META = {"question_summary": "问上下文怎么组装", "answer_summary": "讲了首尾放关键片段", "misconception": "MIS-RAG-005-01", "strategy": "example"}
CHOICE = {"type": "choice", "item_kind": "diagnostic", "is_transfer": False, "stem": "上下文只够放 2 段，怎么选？",
          "options": [{"text": "按相关性选 2 段放首尾", "correct": True}, {"text": "全塞进去", "correct": False, "misconception": "MIS-RAG-005-01"}],
          "explanation": "<p>预算有限，要挑。</p>"}


def fake_llm():
    from fastapi import FastAPI, Request
    from fastapi.responses import StreamingResponse
    app = FastAPI()

    @app.get("/v1/models")
    def models():
        return {"object": "list", "data": [{"id": "fake", "object": "model", "context_length": 131072}]}

    @app.post("/v1/chat/completions")
    async def chat(request: Request):
        body = await request.json()
        text = "\n".join(m["content"] if isinstance(m.get("content"), str) else json.dumps(m.get("content"), ensure_ascii=False)
                         for m in body.get("messages", []))
        SEEN.append(text)
        reply = json.dumps(META if "question_summary" in text else CHOICE, ensure_ascii=False) if "只输出" in text else ANSWER

        def chunks():
            for i, ch in enumerate(reply):
                delta = {"role": "assistant", "content": ch} if i == 0 else {"content": ch}
                yield "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "created": 0, "model": "fake",
                                             "choices": [{"index": 0, "delta": delta, "finish_reason": None}]}) + "\n\n"
            yield "data: " + json.dumps({"id": "x", "object": "chat.completion.chunk", "created": 0, "model": "fake",
                                         "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}) + "\n\n"
            yield "data: [DONE]\n\n"
        return StreamingResponse(chunks(), media_type="text/event-stream")
    return app


def serve(app, port):
    import uvicorn
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    for _ in range(100):
        if server.started:
            return
        time.sleep(0.1)
    raise RuntimeError(f"{port} 没起来")


def main():
    import httpx
    os.environ["CHECK_TUTOR_KEY"] = "fake"
    ht.setup_home(pathlib.Path(tempfile.mkdtemp()) / "_hermes")
    ht.hide_machine_info()
    args = ht.argparse.Namespace(model="fake", base_url="http://127.0.0.1:18197/v1", key_env="CHECK_TUTOR_KEY")
    serve(fake_llm(), 18197)
    serve(ht.build_app(args), 18198)
    context = {"course_id": "RAG", "version": "v0.2.0", "session_id": "S02", "kp_id": "KP-RAG-005", "page_id": "PG-S02-001",
               "trigger": "ask", "hint_level": 0, "recent_answers": []}
    kp = {"title": "上下文组装与提示组织", "objectives": ["说清提示词的组织方式"], "misconceptions": {"MIS-RAG-005-01": "认为上下文越长越好"}}
    results, deltas, done = {}, [], None
    with httpx.stream("POST", "http://127.0.0.1:18198/chat", json={"message": "上下文是不是越长越好？", "context": context, "kp": kp,
                                                                  "page": {"title": "PG-S02-001"}}, timeout=120) as r:
        for line in r.iter_lines():
            if line.startswith("data: "):
                data = json.loads(line[6:])
                deltas.append(data.get("text", "")) if "text" in data else None
                done = data if "question_summary" in data or "message" in data else done
    results["流式回答"] = len(deltas) > 3 and "".join(deltas) == ANSWER
    results["摘要和误区假设"] = done == META
    hint = {**context, "trigger": "hint", "hint_level": 2}
    httpx.post("http://127.0.0.1:18198/chat", json={"message": "", "context": hint, "kp": kp}, timeout=120)
    results["提示带上级别"] = any("第 2 级提示" in t for t in SEEN)
    block = httpx.post("http://127.0.0.1:18198/write", json={"brief": {"task": "diagnostic", "purpose": "诊断", "kp": kp,
                                                                         "write": {"html_tags": ["p"]}}}, timeout=120).json()
    results["出题拿到 JSON"] = block.get("block") == CHOICE
    httpx.post("http://127.0.0.1:18198/write", json={"brief": {"task": "variant", "write": {}}, "retry": {"block": {"stem": "旧题"}, "problems": ["options.0: 不是对象"]}},
               timeout=120)
    results["格式不对时带上问题重写"] = "旧题" in SEEN[-1] and "options.0: 不是对象" in SEEN[-1]
    home, user = str(pathlib.Path.home()), getpass.getuser()
    results["不带本机用户名和路径"] = not any(home in t or home.replace("\\", "/") in t or f"\\{user}\\" in t for t in SEEN)
    for name, ok in results.items():
        print(f"{'通过' if ok else '没过'}  {name}")
    sys.exit(0 if all(results.values()) else 1)


if __name__ == "__main__":
    main()
