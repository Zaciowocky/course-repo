"""学伴服务：在 Hermes 的环境里跑，用 Hermes AIAgent 调模型（默认 DeepSeek），工作台把提问、提示、出题、写补充转发过来。
任务书 2.2（Hermes 学伴 Agent：提示四级、误区假设提取）；技术规格“工作台 ↔ 学伴”：本地 HTTP + JSON、SSE 流式回答，
进程内调用不顺则转发常驻 Hermes 进程、接口不变——Hermes 要 Python 3.14、工作台在别的环境，所以走转发。

    <Hermes 环境的 python> student/tutor/hermes_tutor.py --port 18100 --home <工作台数据目录>/_hermes
    一般不用手动起：工作台加 --hermes <Hermes 环境的 python> 会自动起它

- 密钥只从环境变量 DEEPSEEK_API_KEY 读（--key-env 可换名字），不写进任何文件；模型、地址用 --model、--base-url 改
- 只监听 127.0.0.1；Hermes 不给任何工具（enabled_toolsets=[]），也不用它自带的长期记忆，学伴记忆在 learner.db、由工作台按学伴的输出写
- 学生原话只在本机和模型服务之间走；Hermes 日志只记 WARNING 以上（INFO 会把原话写进日志）
- 课程内容（知识点、教学目标、误区、本页题目）由工作台随请求带来：Hermes 环境没有 PyYAML，不读课程包

接口：GET /health；POST /chat {message, context, kp, page} → SSE（delta / done / error）；POST /write {brief, retry?} → {block}（retry：上次写的和没过检查的地方）
"""
import argparse
import asyncio
import json
import os
import pathlib
import re
import sys

LEVELS = {1: "定位", 2: "概念", 3: "步骤", 4: "答案讲解"}
HINT_RULES = {
    1: "定位：只说这道题考的是哪个知识点、该回到本页哪一段去看，不讲概念内容，不碰选项",
    2: "概念：讲清做这道题要用到的概念，不分析具体选项，不说答案",
    3: "步骤：给出一步步怎么想、怎么排除，不说最后选哪个",
    4: "答案讲解：给出答案并讲清为什么，点出常见的错",
}
KINDS = {"example": "例子", "analogy": "类比", "diagram": "图示", "code": "代码", "counterexample": "反例"}
SOUL = """你是本课程的学伴，帮学生学懂课件里的知识点。
- 只依据课件和课程资料回答；资料里没有的就直说不知道，建议学生问老师。
- 回答简短，一次只讲一个要点，用中文，不用 Markdown 标题和表格。
- 学生求提示时只给要求的那一级，不跳级；没到“答案讲解”不说答案是哪个选项。
- 不评价学生的性格和能力，不和其他同学比较，不打听学生的个人信息。
"""


def setup_home(home):
    """Hermes 启动时读 HERMES_HOME：人设 SOUL.md、日志级别。必须在 import run_agent 之前写好。"""
    home.mkdir(parents=True, exist_ok=True)
    os.environ["HERMES_HOME"] = str(home)
    (home / "SOUL.md").write_text(SOUL, encoding="utf8")
    (home / "config.yaml").write_text("logging:\n  level: WARNING\n", encoding="utf8")


def hide_machine_info():
    """Hermes 会把用户名、用户目录、Python 版本等本机信息附进系统提示，随请求发给模型服务，又没有开关：换成空。
    学伴没有终端和文件工具，这些对回答没用（docs/hermes-inproc-verification.md 第 10 周验证时发现）。"""
    import agent.prompt_builder as pb
    import agent.system_prompt as sp
    import tools.env_probe as probe
    pb.build_environment_hints = lambda *a, **k: ""
    sp._active_profile_line = lambda *a, **k: ""
    probe.get_environment_probe_line = lambda *a, **k: ""


def background(body):
    """把上下文包和课程内容写成给模型的背景。"""
    ctx, kp, page = body["context"], body.get("kp") or {}, body.get("page") or {}
    names = kp.get("misconceptions") or {}
    lines = [f"课程 {ctx['course_id']}（版本 {ctx['version']}），知识点「{kp.get('title', ctx['kp_id'])}」。",
             "教学目标：" + "；".join(kp.get("objectives", [])),
             "这个知识点登记过的常见误区：" + ("；".join(f"{c}：{n}" for c, n in names.items()) or "无")]
    if page.get("title"):
        lines.append(f"学生在看的页面：{page['title']}。")
    if page.get("activity"):
        told = "含答案要点" if ctx["hint_level"] >= 4 else "只有题目，答案要点到答案讲解这一级才给你，现在不要猜答案是哪个选项"
        lines.append(f"本页的即学即测（{told}）：{page['activity']}")
    recent = ctx.get("recent_answers") or []
    if recent:
        wrong = [r for r in recent if r["result"] in ("incorrect", "partial")]
        codes = sorted({r["misconception"] for r in wrong if r.get("misconception")})
        lines.append(f"学生最近 {len(recent)} 次作答做错 {len(wrong)} 次" + (f"，犯过的误区：{'、'.join(codes)}" if codes else "") + "。")
    if ctx["trigger"] == "hint":
        level = ctx["hint_level"]
        lines.append(f"学生点了“给点提示”，这次给第 {level} 级提示（{HINT_RULES[level]}）。只给这一级，150 字以内。")
    else:
        lines.append("学生打字提问。200 字以内回答，优先举例子；如果看得出学生有误区，温和地点出来。")
    return "\n".join(lines)


def meta_prompt(body, answer):
    names = (body.get("kp") or {}).get("misconceptions") or {}
    return ("下面是学生的一次提问和学伴的回答。只输出一个 JSON 对象，不要别的文字：\n"
            '{"question_summary": "一句话概括学生问了什么，不照抄原话，30 字以内", '
            '"answer_summary": "一句话概括怎么回答的，60 字以内", '
            f'"misconception": "学生的问题暴露的误区编码，只能从 {list(names)} 里选；看不出就填 null；有误区但不在里面填 other", '
            f'"strategy": "回答主要用的讲法，只能是 {list(KINDS)} 之一"}}\n\n'
            f"学生的问题：{body['message']}\n学伴的回答：{answer}")


CHOICE_FORMAT = ('{"type": "choice", "item_kind": "<照要求>", "is_transfer": true/false, "stem": "题干", '
                 '"options": [{"text": "选项", "correct": true/false, "feedback": "选了之后看到的一句话", "misconception": "误区编码（只给错误选项，只能填材料里 misconceptions 登记过的，对不上就省略）"}], '
                 '"explanation": "<p>讲解</p>"}（options 里每一项都是对象，不能是字符串；没有 answer、explain 这类字段）')
WRITE_RULES = {
    "choice": ("输出一道单选题，JSON 格式：" + CHOICE_FORMAT + "。"
               "选项 3—4 个，恰好一个正确，正确选项不带 misconception；错误选项尽量各对着一个登记过的误区，要求了 misconception_option 就必须有一个错误选项对着它；"
               "题干、选项、反馈都是纯文字，每段不超过 300 字；讲解是受限 HTML，只能用这些标签且不带属性：{tags}；"
               "prefer_transfer 为真时出迁移题（换一个新情境用这个知识点），is_transfer 填 true。不要和原题一样。"),
    "overlay": ("写一份补充，JSON 格式：{\"title\": \"40 字以内\", \"sources\": [从给的 sources 里选], \"blocks\": [...]}，只有这三个字段。"
                "blocks 1—4 个，可用：{\"type\": \"html\", \"html\": \"...\", \"covers\": [目标编号]}、"
                "{\"type\": \"steps\", \"covers\": [...], \"steps\": [{\"title\": \"第一步\", \"html\": \"...\"}, ...]}（2—6 步）、"
                "{\"type\": \"reveal\", \"summary\": \"点开看\", \"html\": \"...\"}、"
                "单选练习 " + CHOICE_FORMAT + "（item_kind 填 followup，可加 covers）。"
                "所有 covers 合起来必须包含 must_cover 里的每个目标编号；html 只能用这些标签且不带属性：{tags}，每段不超过 2000 字；"
                "按 overlay.kind 写：prerequisite_patch 补先修知识，worked_example 用 steps 讲一道例题，variant_practice 换个说法再练，"
                "transfer_task 换到新情境用，extend_reading 讲得更深一点；"
                "有 misconception 就围绕它讲清为什么错；最后放一道单选练习。"),
}


def write_prompt(brief, retry=None):
    kind = "overlay" if brief["task"] == "overlay" else "choice"
    tags = "、".join(brief["write"].get("html_tags", []))
    rule = WRITE_RULES[kind].replace("{tags}", tags)
    if kind == "overlay" and brief["write"].get("no_choice"):
        rule = rule.replace("单选练习 " + CHOICE_FORMAT + "（item_kind 填 followup，可加 covers）。", "")
        rule = rule.replace(
            "最后放一道单选练习。",
            "本页是纯阅读补充：不要出选择题、不要选项、不要追问；"
            "按 profile 的 goal、depth、explain_pref、pace 调整深浅、例子和节奏，只写帮助理解这一页的讲解。")
    text = (f"任务：{brief.get('purpose') or brief['task']}\n"
            + rule
            + "\n只输出这一个 JSON 对象，不要别的文字。\n要求和材料：\n" + json.dumps(brief, ensure_ascii=False))
    if retry:
        text += ("\n\n你上次写的是：\n" + json.dumps(retry.get("block"), ensure_ascii=False)
                 + "\n检查没通过：" + "；".join(map(str, retry.get("problems", [])))[:1500] + "\n改好后重新输出完整的 JSON。")
    return text


def parse_json(text):
    """模型的回答里取出那个 JSON 对象（可能包在 ``` 里）。"""
    found = re.search(r"\{.*\}", text or "", re.S)
    if not found:
        raise ValueError("回答里没有 JSON")
    return json.loads(found.group(0))


def build_app(args):
    from fastapi import FastAPI, HTTPException
    from fastapi.responses import StreamingResponse
    from run_agent import AIAgent

    key = os.environ.get(args.key_env, "")
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    def agent(system, on_delta=None):
        return AIAgent(base_url=args.base_url, api_key=key, model=args.model, quiet_mode=True,
                       enabled_toolsets=[],           # 一个工具也不给
                       skip_memory=True,              # 不用 Hermes 自带的长期记忆
                       skip_context_files=True,       # 不读工作目录里的 AGENTS.md 等
                       load_soul_identity=True,       # 读 SOUL.md（学伴人设）
                       max_iterations=2, ephemeral_system_prompt=system, stream_delta_callback=on_delta)

    def once(system, message):
        return agent(system).run_conversation(user_message=message).get("final_response") or ""

    @app.get("/health")
    def health():
        return {"ok": True, "model": args.model, "base_url": args.base_url}

    @app.post("/chat")
    async def chat(body: dict):
        if not isinstance(body.get("message"), str) or not isinstance(body.get("context"), dict):
            raise HTTPException(422, "要 message 和 context")
        loop, queue, holder = asyncio.get_running_loop(), asyncio.Queue(), {}

        def on_delta(text):                       # Hermes 的后台线程里调用
            if text:
                loop.call_soon_threadsafe(queue.put_nowait, ("delta", {"text": text}))

        def turn():
            holder["agent"] = a = agent(background(body), on_delta)
            message = body["message"] or "给点提示"
            answer = a.run_conversation(user_message=message).get("final_response") or ""
            if body["context"]["trigger"] != "ask":
                return {}
            try:                                  # 摘要、误区假设、讲法：再问一次，只要 JSON
                return parse_json(once("你只输出 JSON。", meta_prompt(body, answer)))
            except Exception:
                return {}

        async def work():
            try:
                queue.put_nowait(("done", await asyncio.to_thread(turn)))
            except Exception as e:
                queue.put_nowait(("error", {"message": f"{type(e).__name__}: {str(e)[:200]}"}))

        holder["task"] = asyncio.create_task(work())   # 留着引用，免得被回收

        async def sse():
            finished = False
            try:
                while True:
                    kind, data = await queue.get()
                    yield f"event: {kind}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
                    if kind in ("done", "error"):
                        finished = True
                        break
            finally:
                if not finished and "agent" in holder:   # 学生关了页面：停掉生成，不浪费额度
                    holder["agent"].interrupt(hard_cancel=True)

        return StreamingResponse(sse(), media_type="text/event-stream")

    @app.post("/write")
    async def write(body: dict):
        brief = body.get("brief")
        if not isinstance(brief, dict) or brief.get("task") not in ("overlay", "variant", "diagnostic"):
            raise HTTPException(422, "要 brief，task 是 overlay / variant / diagnostic")
        try:
            retry = body.get("retry") if isinstance(body.get("retry"), dict) else None
            text = await asyncio.to_thread(once, "你是课程学伴，按要求出题或写补充。你只输出 JSON。", write_prompt(brief, retry))
            return {"block": parse_json(text)}
        except Exception as e:
            raise HTTPException(502, f"学伴没写出来：{type(e).__name__}: {str(e)[:200]}")

    return app


def main(argv=None):
    parser = argparse.ArgumentParser(description="学伴服务（Hermes）")
    parser.add_argument("--port", type=int, default=18100)
    parser.add_argument("--home", default=str(pathlib.Path(__file__).resolve().parents[1] / "workbench/data/_hermes"),
                        help="Hermes 的数据目录（人设、日志），放在工作台数据目录里，不进 git")
    parser.add_argument("--model", default="deepseek-chat")
    parser.add_argument("--base-url", default="https://api.deepseek.com/v1")
    parser.add_argument("--key-env", default="DEEPSEEK_API_KEY", help="从哪个环境变量读密钥")
    args = parser.parse_args(argv)
    if not os.environ.get(args.key_env):
        sys.exit(f"没有设环境变量 {args.key_env}（模型服务的 API 密钥），学伴服务没法起")
    setup_home(pathlib.Path(args.home))
    hide_machine_info()
    import uvicorn
    print(f"学伴服务 http://127.0.0.1:{args.port}（模型 {args.model}）", flush=True)
    uvicorn.run(build_app(args), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
