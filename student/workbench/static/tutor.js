// 工作台注入到课件页末尾的第三个脚本：右下角“问学伴”。打字提问、点“给点提示”（四级：定位、概念、步骤、答案讲解）、
// 请学伴补一段讲解。回答由学伴一段段推过来（POST /api/ask，SSE）；面板在 Shadow DOM 里，不受课件样式影响，回答的排版见 answer.js。
// 这一页的题做对了，提示层级由后端归零。
(() => {
  const PAGE = document.currentScript.dataset.wbPage;
  const HEADERS = { "Content-Type": "application/json", "X-Workbench": "1" };
  const KINDS = { example: "例子", analogy: "类比", diagram: "图示", code: "代码", counterexample: "反例" };
  const CSS = `
    * { box-sizing: border-box; font: 14px/1.6 "Segoe UI", "Microsoft YaHei", sans-serif; }
    button { cursor: pointer; border-radius: 6px; padding: 4px 12px; border: 1px solid #b07d00; background: #b07d00; color: #fff; }
    button.ghost { background: #fff; color: #7a5600; }
    button:disabled { opacity: .5; cursor: default; }
    .toggle { float: right; padding: 8px 16px; box-shadow: 0 2px 8px rgba(0,0,0,.2); }
    .panel { width: min(380px, calc(100vw - 32px)); margin-bottom: 8px; background: #fff; color: #1f2933;
             border: 1px solid #d7dee6; border-radius: 10px; box-shadow: 0 4px 16px rgba(0,0,0,.18); padding: 10px 12px; }
    .panel[hidden] { display: none; }
    .head { display: flex; justify-content: space-between; align-items: baseline; color: #0f2740; }
    .log { max-height: 50vh; overflow-y: auto; margin: 6px 0; }
    .log p { margin: 6px 0; white-space: pre-wrap; overflow-wrap: anywhere; }
    .answer > * { margin: 6px 0; overflow-wrap: anywhere; }
    .answer ul, .answer ol { padding-left: 1.5em; }
    .answer strong { font-weight: 600; }
    .answer code { font-family: Consolas, monospace; font-size: 13px; background: #eef2f7; border-radius: 4px; padding: 1px 4px; }
    .answer pre { background: #eef2f7; border-radius: 6px; padding: 8px 10px; overflow-x: auto; overflow-wrap: normal; }
    .answer pre code { background: none; padding: 0; white-space: pre; }
    .me { text-align: right; color: #1d4ed8; }
    .meta { font-size: 13px; color: #64748b; }
    .bad { color: #b91c1c; }
    textarea { width: 100%; padding: 4px 8px; border: 1px solid #cbd5e1; border-radius: 6px; resize: vertical; }
    .row { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }
    .x { background: none; border: 0; color: #64748b; padding: 0 4px; }`;
  const el = (tag, props = {}, ...kids) => {
    const node = Object.assign(document.createElement(tag), props);
    node.append(...kids);
    return node;
  };

  const host = el("div");
  host.style.cssText = "position: fixed; right: 16px; bottom: 64px; z-index: 2147483000;";   // 右下角 16px 处是补充状态条（overlay.js）
  const root = host.attachShadow({ mode: "open" });
  const title = el("b", { textContent: "学伴" });
  const close = el("button", { className: "x", textContent: "收起", type: "button" });
  const log = el("div", { className: "log" });
  log.setAttribute("aria-live", "polite");
  const input = el("textarea", { rows: 2, maxLength: 1000, placeholder: "哪里没懂？直接问（Enter 发送，Shift+Enter 换行）" });
  const send = el("button", { textContent: "发送", type: "button" });
  const hint = el("button", { className: "ghost", textContent: "给点提示", type: "button" });
  const more = el("button", { className: "ghost", textContent: "补一段讲解", type: "button" });
  const panel = el("div", { className: "panel", hidden: true }, el("div", { className: "head" }, title, close),
    log, input, el("div", { className: "row" }, send, hint, more));
  const toggle = el("button", { className: "toggle", textContent: "问学伴", type: "button" });
  root.append(el("style", { textContent: CSS }), panel, toggle);
  document.body.append(host);

  let busy = false;
  let ready = false;
  const note = (text, cls = "meta") => {
    log.append(el("p", { className: cls, textContent: text }));
    log.scrollTop = log.scrollHeight;
  };
  const why = (b) => b.detail || b.message || "没成";

  async function refresh() {
    const res = await fetch(`/api/ask/${PAGE}`);
    if (!res.ok) return;
    const s = await res.json();
    ready = s.tutor;
    title.textContent = s.standin ? "学伴（替身，只照模板答）" : "学伴";
    hint.textContent = s.next ? `给点提示（第 ${s.hint_level + 1} 级：${s.next}）` : "提示已经给到答案讲解";
    hint.disabled = busy || !ready || !s.next;
    send.disabled = more.disabled = busy || !ready;
    if (!ready && !log.childElementCount) note("学伴还没接入。启动工作台时加 --standin，可以先用替身学伴把流程走一遍。");
  }

  // 读 SSE：一段 “event: …\ndata: {…}” 以空行结束
  async function ask(body, said) {
    busy = true;
    send.disabled = hint.disabled = more.disabled = true;
    if (said) log.append(el("p", { className: "me", textContent: said }));
    const out = el("div", { className: "answer" });
    let text = "";
    log.append(out);
    try {
      const res = await fetch("/api/ask", { method: "POST", headers: HEADERS, body: JSON.stringify({ page_id: PAGE, ...body }) });
      if (!res.ok) {
        out.className = "bad";
        out.textContent = why(await res.json());
        return;
      }
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buf = "";
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        for (let cut = buf.indexOf("\n\n"); cut >= 0; cut = buf.indexOf("\n\n")) {
          const chunk = buf.slice(0, cut);
          buf = buf.slice(cut + 2);
          const kind = (/^event: (.*)$/m.exec(chunk) || [])[1];
          const data = JSON.parse((/^data: (.*)$/m.exec(chunk) || [])[1] || "{}");
          if (kind === "delta") out.replaceChildren(window.wbAnswer(text += data.text));
          else if (kind === "error") note(data.message, "bad");
          else if (kind === "done") finish(data);
          log.scrollTop = log.scrollHeight;
        }
      }
    } catch (e) {
      note("连不上工作台，过一会儿再试", "bad");
    } finally {
      busy = false;
      refresh();
    }
  }

  function finish(d) {
    if (d.misconception) note(`学伴猜你可能卡在：${d.misconception.name}`);
    if (!d.strategy) return;
    const row = el("p", { className: "meta" }, `这次用${KINDS[d.strategy]}讲的，有用吗？ `);
    for (const [rating, text] of [["up", "有用"], ["down", "没用"]]) {
      const b = el("button", { className: "ghost", textContent: text, type: "button" });
      b.onclick = async () => {
        const res = await fetch("/api/ask/rate", { method: "POST", headers: HEADERS,
          body: JSON.stringify({ kp_id: d.kp_id, kind: d.strategy, rating }) });
        row.replaceChildren(res.ok ? "记下了，下次挑讲法时参考" : "没记上");
      };
      row.append(b, " ");
    }
    log.append(row);
  }

  toggle.onclick = () => {
    panel.hidden = !panel.hidden;
    toggle.textContent = panel.hidden ? "问学伴" : "收起学伴";
    if (!panel.hidden) refresh();
  };
  close.onclick = toggle.onclick;
  send.onclick = () => {
    const text = input.value.trim();
    if (!text || busy) return;
    input.value = "";
    ask({ message: text }, text);
  };
  input.addEventListener("keydown", (e) => {
    if (e.key !== "Enter" || e.shiftKey || e.isComposing) return;   // 输入法选字时按的 Enter 不算
    e.preventDefault();
    send.click();
  });
  hint.onclick = () => ask({ hint: true }, "给点提示");
  more.onclick = async () => {
    more.disabled = true;
    note("学伴在写补充……");
    const res = await fetch("/api/overlays/generate", { method: "POST", headers: HEADERS, body: JSON.stringify({ page_id: PAGE, reason: "ask" }) });
    const out = await res.json();
    if (res.ok && ["saved", "reused"].includes(out.outcome)) {
      note(out.outcome === "saved" ? "补好了，刷新页面就能看到" : "以前补过合适的，直接用那份，刷新页面就能看到");
      setTimeout(() => location.reload(), 1200);
    } else if (res.ok) {                       // 画像还没定（做题少、刚改版）：先诊断，不补
      note("学伴还摸不准你这个知识点学得怎样，先不补讲解；做几道题后再来");
    } else {
      note(`这次没补成（${(out.problems || [why(out)])[0].replace(/^[a-z]+: /, "")}），先用提示`, "bad");
    }
    more.disabled = !ready;
  };
  document.addEventListener("course:answer", () => setTimeout(refresh, 500));   // 做对了提示层级归零
})();
