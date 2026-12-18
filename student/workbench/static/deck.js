// 放映页（docs/deck-mode.md）：中间放映 deck，右边“这页不懂”的题包和问学伴。
// - deck 由 /deck/frame 送来：工作台已经按锚点插好学伴插页，翻页时 deck 发 {type:'wb-slide', at, total, wb}
// - 学伴按画像预生成：先给每个知识点准备插页，再从当前页往后备题包（POST /api/deck/prepare）
// - 进页 / 离页、点“这页不懂”、做题都记进本机 learner.db（POST /api/events）；做题结果由工作台判，进画像
(() => {
  const HEADERS = { "Content-Type": "application/json", "X-Workbench": "1" };
  const WINDOW = 10;                         // 题包预生成窗口：当前页往后几页
  const TIERS = { unseen: "还没定档", gap: "有缺口", partial: "初步掌握", transfer: "可迁移" };
  const $ = (id) => document.getElementById(id);
  const el = (tag, props = {}, ...kids) => {
    const node = Object.assign(document.createElement(tag), props);
    node.append(...kids.filter((k) => k !== null && k !== undefined));
    return node;
  };
  const post = (url, body) => fetch(url, { method: "POST", headers: HEADERS, body: JSON.stringify(body) });
  const record = (body) => post("/api/events", body).catch(() => {});

  let info = null;                           // /api/deck
  let pages = {};                            // page_id → 页信息（含 pack）
  let order = [];                            // 放映顺序：{page} 或 {insert}
  let at = -1, cur = {}, enteredAt = 0;      // 当前是第几张（含插页）、它的 wb 标注、进页时刻
  let tried = new Set(), busy = false, stopped = false;
  let working = null, urgent = null;         // 正在备哪一页；学生点了“这页不懂”、要先备的那一页
  const failed = new Map();                  // 没备成的页 → 原因（可以重试）
  const seen = new Set(), lost = new Set(), revealed = new Set();
  const frame = $("frame");

  // ---------- 受限 HTML：按白名单重建，不带任何属性 ----------
  function rich(text) {
    const allowed = new Set((info && info.html_tags) || ["p", "ul", "ol", "li", "strong", "em", "code", "br"]);
    const doc = new DOMParser().parseFromString(`<div>${text}</div>`, "text/html");
    const copy = (node) => {
      if (node.nodeType === Node.TEXT_NODE) return document.createTextNode(node.textContent);
      if (node.nodeType !== Node.ELEMENT_NODE) return null;
      const tag = node.tagName.toLowerCase();
      const out = allowed.has(tag) ? document.createElement(tag) : document.createDocumentFragment();
      node.childNodes.forEach((c) => { const k = copy(c); if (k) out.append(k); });
      return out;
    };
    const box = el("div", { className: "rich" });
    doc.body.firstChild.childNodes.forEach((c) => { const k = copy(c); if (k) box.append(k); });
    return box;
  }

  // ---------- 载入 ----------
  async function load() {
    const res = await fetch("/api/deck");
    if (!res.ok) throw new Error((await res.json()).detail || "打不开");
    info = await res.json();
    pages = Object.fromEntries(info.pages.map((p) => [p.page_id, p]));
    order = [];
    for (const p of info.pages) {
      order.push({ page: p.page_id });
      info.inserts.filter((x) => x.page_id === p.page_id).sort((a, b) => (a.id < b.id ? 1 : -1))
        .forEach((x) => order.push({ insert: x }));
    }
    info.pages.filter((p) => p.read).forEach((p) => seen.add(p.page_id));     // 以前看过的页也算
    $("course-title").textContent = info.course.title;
    $("course-version").textContent = `${info.course.id} v${info.course.version}`;
    document.title = `${info.course.title} · 放映`;
    drawRail();
  }

  function openFrame(keepPage) {
    const target = keepPage ? order.findIndex((o) => o.page === keepPage) : 0;
    frame.onload = () => { if (target > 0) frame.contentWindow.postMessage({ type: "wb-to", at: target }, location.origin); };
    frame.src = "/deck/frame";
  }

  // ---------- 进度条：一格一页，连着讲同一个知识点的页是一段，看过的按档位上色 ----------
  const nameOf = (p) => p.title.replace(` · ${info.course.title}`, "");

  function drawRail() {
    const segs = [];
    let kp = null;
    order.forEach((o, i) => {
      const p = pages[o.page || o.insert.page_id];
      if (p.kp_id !== kp) {
        segs.push(el("div", { className: `seg ${p.tier}` }));
        kp = p.kp_id;
      }
      const cls = o.insert ? "ins" : [seen.has(o.page) && "seen", lost.has(o.page) && "lost"].filter(Boolean).join(" ");
      const tip = o.insert ? `学伴插页：${o.insert.title}` : `第 ${p.slide} 页 · ${nameOf(p)}`;
      segs[segs.length - 1].append(el("i", { className: `${cls}${i === at ? " cur" : ""}`, title: tip, onclick: () => go(i, true) }));
    });
    for (const s of segs) s.style.flexGrow = s.childElementCount;
    $("rail").replaceChildren(...segs);
  }

  function go(step, absolute = false) {
    frame.contentWindow.postMessage(absolute ? { type: "wb-to", at: step } : { type: "wb-go", step }, location.origin);
  }

  // ---------- 翻页：记进页 / 离页，更新底栏 ----------
  window.addEventListener("message", (e) => {
    if (e.origin !== location.origin || e.source !== frame.contentWindow) return;
    const d = e.data || {};
    if (d.type !== "wb-slide" || d.at === at) return;
    leave();
    at = d.at;
    cur = d.wb || {};
    if (cur.page) {
      record({ page_id: cur.page, op: "page_enter", ...inserted() });
      enteredAt = Date.now();
      if (!cur.overlay) seen.add(cur.page);
    }
    bar(d.total);
    drawRail();
    showPack();
    pump();
  });

  const inserted = () => (cur.overlay ? { overlay_id: cur.overlay } : {});     // 当前是学伴插页：带上是哪一张

  function leave() {
    if (cur.page && enteredAt) {
      record({ page_id: cur.page, op: "page_leave", ...inserted(), duration_s: Math.min(3600, Math.round((Date.now() - enteredAt) / 1000)) });
    }
    enteredAt = 0;
  }
  window.addEventListener("pagehide", leave);

  function bar(total) {
    const p = pages[cur.page];
    $("prev").disabled = at <= 0;
    $("next").disabled = at >= total - 1;
    const kp = $("kp");
    if (cur.overlay) {
      const x = info.inserts.find((i) => i.id === cur.overlay) || {};
      $("pos").textContent = p ? `第 ${p.slide} 页之后` : "插页";
      kp.className = "kp";
      kp.textContent = "学伴插页";
      $("title").textContent = x.title || "";
      $("lost").disabled = true;
    } else if (p) {
      $("pos").replaceChildren(el("b", { textContent: p.slide }), ` / ${info.pages.length}`);
      kp.className = `kp ${p.tier}`;
      const chapter = info.kps[p.kp_id] || p.kp_id, tier = TIERS[p.tier] || p.tier;
      const cover = /^第 \d+ 页$/.test(nameOf(p));        // 封面、分节页没有标题：写章名，不重复页码
      $("title").textContent = cover ? chapter : nameOf(p);
      kp.textContent = cover ? tier : `${chapter} · ${tier}`;
      $("lost").disabled = false;
    } else {
      $("pos").textContent = `第 ${at + 1} 张`;
      kp.className = "kp";
      kp.textContent = "";
      $("title").textContent = "";
      $("lost").disabled = true;
    }
  }

  // ---------- 预生成：先插页，再按窗口备题包 ----------
  async function prepare(page_id, kind) {
    let res, out;
    try {
      res = await post("/api/deck/prepare", { page_id, kind });
      out = await res.json().catch(() => ({}));
    } catch (e) {
      return { why: "连不上工作台" };
    }
    if (res.status === 503 && !out.code) { stopped = true; return { why: "学伴没接入" }; }
    if (res.ok && ["saved", "reused"].includes(out.outcome)) return out;
    const why = (out.problems || [])[0] || out.message || out.detail || (out.outcome === "diagnose" ? out.why : "") || `出错了（${res.status}）`;
    return { why: String(why).replace(/^[a-z_]+: /, "") };
  }

  function status(text, done = false) {
    $("prep").textContent = text;
    $("prep").classList.toggle("done", done);
  }

  async function prepInserts() {
    if (!info.tutor) { status("学伴没接入：只能看课件"); stopped = true; return; }
    const firsts = Object.values(info.first_pages);
    let added = 0;
    for (const [i, pid] of firsts.entries()) {
      status(`学伴在看你的画像，准备插页 ${i + 1}/${firsts.length}`);
      const out = await prepare(pid, "insert_slide");
      if (stopped) return;
      if (out.outcome === "saved") added += 1;
    }
    if (added) {                               // 有新插页：重新载入放映，停在原来那页
      const keep = cur.page || null;
      await load();
      at = -1;
      openFrame(keep);
    }
  }

  function packCount() {
    return info.pages.filter((p) => p.pack).length;
  }

  async function pump(first = null) {
    if (busy || stopped || !info) return;
    busy = true;
    try {
      for (;;) {
        const start = Math.max(0, info.pages.findIndex((p) => p.page_id === cur.page));
        if (first) urgent = first;
        first = null;
        const todo = (id) => id && !pages[id].pack && !tried.has(id);
        const want = todo(urgent) ? urgent
          : info.pages.slice(start, start + WINDOW + 1).map((p) => p.page_id).find(todo);
        if (!want) break;
        if (want === urgent) urgent = null;
        tried.add(want);
        working = want;
        if (want === cur.page) showPack();
        status(`学伴在备第 ${pages[want].slide} 页的题和解析……`);
        const out = await prepare(want, "explain_pack");
        working = null;
        if (out.overlay) { pages[want].pack = out.overlay; failed.delete(want); }
        else failed.set(want, out.why);
        if (want === cur.page) showPack();
        if (stopped) break;
      }
    } finally {
      busy = false;
      if (!stopped) status(`学伴已备好 ${packCount()} 页的题和解析`, true);
    }
  }

  // ---------- 这页不懂 ----------
  function tab(which) {
    for (const name of ["pack", "chat"]) {
      $(`tab-${name}`).setAttribute("aria-selected", String(name === which));
      $(`pane-${name}`).hidden = name !== which;
    }
    $("aside").scrollIntoView({ block: "nearest" });      // 手机上学伴在幻灯片下面，点了就滚过去
  }
  $("tab-pack").onclick = () => tab("pack");
  $("tab-chat").onclick = () => tab("chat");

  function side(open) {                      // 收起学伴，幻灯片占满整行
    $("main").classList.toggle("wide", !open);
    $("side").setAttribute("aria-expanded", String(open));
    $("side").textContent = open ? "收起学伴" : "打开学伴";
  }
  $("side").onclick = () => side($("main").classList.contains("wide"));

  $("lost").onclick = () => {
    const pid = cur.page;
    if (!pid || cur.overlay) return;
    if (!revealed.has(pid)) {                  // 每页第一次点：记一次纠结信号
      revealed.add(pid);
      record({ page_id: pid, op: "overlay_reveal" });
    }
    lost.add(pid);
    drawRail();
    side(true);
    tab("pack");
    showPack(true);
    if (!pages[pid].pack) retry(pid);
  };

  function retry(pid) {                      // 没备成的再试一次；正在排队的提到最前
    if (working === pid) return;
    failed.delete(pid);
    tried.delete(pid);
    urgent = pid;
    showPack(true);
    pump();
  }

  function showPack(opened = false) {
    const pane = $("pane-pack");
    const p = pages[cur.page];
    if (!p || cur.overlay) {
      pane.replaceChildren(el("p", { className: "empty", textContent: "这是学伴为你加的一页。看完翻到下一页，有问题随时问学伴。" }));
      return;
    }
    if (!opened && !revealed.has(p.page_id)) {
      pane.replaceChildren(el("p", { className: "empty" }, "翻到哪页觉得没懂，点下方的", el("b", { textContent: "这页不懂" }),
        `：学伴按你的学习情况，提前给这一页准备了几道题和解析。${p.pack ? "（这一页已经备好）" : ""}`));
      return;
    }
    if (!p.pack) {
      const why = failed.get(p.page_id);
      let note;
      if (stopped) note = el("p", { className: "empty", textContent: "学伴没接入，这一页没有备好的题。可以直接问学伴。" });
      else if (why && working !== p.page_id) {
        note = el("div", { className: "still" }, el("span", { textContent: `这一页的题没备成：${why}` }),
          el("button", { type: "button", textContent: "再试一次", onclick: () => retry(p.page_id) }));
      } else {
        note = el("p", { className: "empty", textContent: working === p.page_id ? "学伴正在给这一页备题，稍等几秒……等不及可以先问学伴。"
          : "排在下一个备，马上开始……" });
      }
      pane.replaceChildren(note, askBox(p));
      return;
    }
    const ov = p.pack;
    const blocks = ov.blocks.filter((b) => b.type === "choice");
    const points = ov.blocks.find((b) => b.type === "reveal");
    let done = 0;
    const tail = el("div");
    const items = blocks.map((b, n) => question(b, n, ov, p, () => {
      done += 1;
      if (done === blocks.length) tail.replaceChildren(askBox(p, true));
    }));
    pane.replaceChildren(
      el("div", { className: "pack-head" }, el("h3", { textContent: ov.title }),
        el("p", { className: "meta", textContent: `按你在「${info.kps[p.kp_id] || p.kp_id}」上的情况（${TIERS[ov.trigger.state] || ov.trigger.state}）准备的` })),
      ...items,
      points ? el("details", { className: "points" }, el("summary", { textContent: points.summary }), rich(points.html)) : null,
      tail);
  }

  function question(b, n, ov, p, onDone) {
    const box = el("div", { className: "q" });
    const tag = b.is_transfer ? "迁移" : b.item_kind === "diagnostic" ? "诊断" : "巩固";
    box.append(el("div", { className: "stem" }, el("span", { className: "tag", textContent: tag }), `${n + 1}. ${b.stem}`));
    const buttons = b.options.map((o, i) => el("button", { type: "button", className: "opt", textContent: o.text, onclick: () => pick(i) }));
    box.append(...buttons);
    function pick(i) {
      buttons.forEach((btn, j) => {
        btn.disabled = true;
        if (b.options[j].correct) btn.classList.add("right");
        else if (j === i) btn.classList.add("wrong");
      });
      const o = b.options[i];
      record({ page_id: p.page_id, op: "answer", overlay_id: ov.id, item_hash: b.item_hash, option: i });
      box.append(el("div", { className: "explain" },
        el("b", { className: "v", textContent: o.correct ? "答对了" : "这个不对" }),
        o.feedback ? el("p", { textContent: o.feedback }) : null, rich(b.explanation)));
      onDone();
    }
    return box;
  }

  function askBox(p, after = false) {
    return el("div", { className: "still" }, el("span", { textContent: after ? "做完了还是不懂？" : "想直接问？" }),
      el("button", { type: "button", textContent: "问学伴", onclick: () => {
        tab("chat");
        $("ask").value = `第 ${p.slide} 页「${p.title}」我没看懂：`;
        $("ask").focus();
      } }));
  }

  // ---------- 问学伴（SSE，同 tutor.js） ----------
  const log = $("log");
  const say = (text, cls = "") => {
    const node = el("p", { className: cls, textContent: text });
    log.append(node);
    log.scrollTop = log.scrollHeight;
    return node;
  };
  let asking = false;
  async function ask() {
    const text = $("ask").value.trim();
    const pid = cur.page;
    if (!text || asking || !pid) return;
    asking = true;
    $("send").disabled = true;
    $("ask").value = "";
    say(text, "me");
    const out = el("div", { className: "answer" });
    let reply = "";
    log.append(out);
    try {
      const res = await post("/api/ask", { page_id: pid, message: text });
      if (!res.ok) {
        const b = await res.json().catch(() => ({}));
        out.classList.add("bad");
        out.textContent = b.detail || b.message || "学伴没回上";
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
          if (kind === "delta") out.replaceChildren(window.wbAnswer(reply += data.text));
          else if (kind === "error") say(data.message, "bad");
          else if (kind === "done" && data.misconception) say(`学伴猜你可能卡在：${data.misconception.name}`, "note");
          log.scrollTop = log.scrollHeight;
        }
      }
    } catch (e) {
      say("连不上工作台，过一会儿再试", "bad");
    } finally {
      asking = false;
      $("send").disabled = false;
    }
  }
  $("send").onclick = ask;
  for (const b of $("quick").children) {     // 常问的几句，点一下就问；输入框里打了一半的字留着
    b.onclick = () => {
      const typed = $("ask").value;
      if (asking) return;
      $("ask").value = b.textContent;
      ask();
      $("ask").value = typed;
    };
  }
  $("ask").addEventListener("keydown", (e) => {
    if (e.key !== "Enter" || e.shiftKey || e.isComposing) return;   // 输入法选字时按的 Enter 不算
    e.preventDefault();
    ask();
  });

  // ---------- 键盘与按钮 ----------
  $("prev").onclick = () => go(-1);
  $("next").onclick = () => go(1);
  $("full").onclick = () => (document.fullscreenElement ? document.exitFullscreen() : document.querySelector(".screen").requestFullscreen());
  document.addEventListener("keydown", (e) => {
    if (e.target.closest("textarea, input")) return;
    if (["ArrowRight", " ", "PageDown"].includes(e.key)) { e.preventDefault(); go(1); }
    else if (["ArrowLeft", "PageUp"].includes(e.key)) { e.preventDefault(); go(-1); }
    else if (e.key === "f" || e.key === "F") $("full").onclick();
  });

  (async () => {
    try {
      await load();
    } catch (e) {
      status(`打不开：${e.message}`);
      return;
    }
    if (!info.tutor) say("学伴还没接入。启动工作台时加 --standin，可以先用替身学伴把流程走一遍。", "note");
    else if (info.standin) say("现在是替身学伴：不连模型，只照模板出题、回答。", "note");
    openFrame(location.hash.slice(1));         // 目录点进来的：/deck#PG-S01-013，从那一页开始放
    await prepInserts();
    pump();
  })();
})();
