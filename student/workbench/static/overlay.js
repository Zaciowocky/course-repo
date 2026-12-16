// 工作台注入到课件页末尾的脚本：取本页补充，插到对应 data-node-id 节点后面。
// 规则见 contracts/overlay-rules.yaml：Shadow DOM 隔离；受限 HTML 按白名单逐个重建节点，不用 innerHTML；纯文本用 textContent。
(() => {
  const PAGE = document.currentScript.dataset.wbPage;
  const READING = document.currentScript.dataset.wbReading === "1";

  const KIND = {
    prerequisite_patch: "补一下前面的知识", worked_example: "分步例题", variant_practice: "变式练习",
    transfer_task: "换个场景试试", extend_reading: "延伸阅读",
  };
  const REASON = {
    gap: "这一块的练习还没过关", misconception: "你做题时选到了一个常见的误区", ask: "你在这里提过问",
    hint: "你在这里用过提示", review: "到了复习的时候", reading: "根据你的学习画像，给你这一页的补充",
  };

  const STYLE = `
    :host { all: initial; display: block; margin: 16px 0; }
    * { box-sizing: border-box; }
    .card { font: 15px/1.7 "Segoe UI", "Microsoft YaHei", sans-serif; color: #1f2933; background: #fffdf5;
            border: 1px solid #e8d9a8; border-left: 4px solid #d99a00; border-radius: 10px; padding: 16px 20px; }
    .top { display: flex; flex-wrap: wrap; gap: 4px 10px; align-items: baseline; }
    .tag { font-size: 12px; font-weight: 600; color: #7a5600; background: #fbeec4; border-radius: 4px; padding: 1px 8px; }
    h3 { font-size: 16px; margin: 0; color: #0f2740; }
    .why, .src { font-size: 13px; color: #5b6470; margin: 4px 0 0; }
    .block { margin-top: 12px; }
    p { margin: 6px 0; } ul, ol { margin: 6px 0; padding-left: 24px; }
    code { background: #f3ecd6; padding: 1px 5px; border-radius: 4px; font: 13px/1.5 Consolas, monospace; overflow-wrap: anywhere; }
    pre { overflow-x: auto; } table { border-collapse: collapse; } td, th { border: 1px solid #e0d4ad; padding: 4px 8px; }
    button { font: inherit; font-size: 14px; cursor: pointer; border-radius: 6px; padding: 5px 14px;
             border: 1px solid #b07d00; background: #b07d00; color: #fff; }
    button:disabled { opacity: .5; cursor: default; }
    button:focus-visible, summary:focus-visible, input:focus-visible { outline: 3px solid #2563eb; outline-offset: 2px; }
    .step { border-left: 2px solid #e0c36a; padding-left: 12px; margin: 10px 0; }
    .step b { display: block; }
    details { background: #f9f2dc; border-radius: 6px; padding: 8px 12px; } summary { cursor: pointer; font-weight: 600; }
    fieldset { border: 0; margin: 0; padding: 0; } legend { font-weight: 600; padding: 0; }
    label { display: flex; gap: 8px; align-items: baseline; padding: 4px 0; cursor: pointer; }
    .fb { font-weight: 600; margin: 8px 0 0; } .fb.ok { color: #15803d; } .fb.bad { color: #b91c1c; }
    .bar { position: fixed; right: 16px; bottom: 16px; z-index: 2147483000; display: flex; gap: 12px; align-items: center;
           font: 13px/1.5 "Segoe UI", "Microsoft YaHei", sans-serif; color: #fff; background: #0f2740; border-radius: 999px;
           padding: 8px 16px; box-shadow: 0 4px 16px rgba(15,39,64,.3); }
    .bar a { color: #9bd3fb; } .bar button { background: transparent; border-color: #5b7a99; padding: 1px 10px; font-size: 13px; }
  `;

  const h = (tag, props = {}, ...children) => {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(props)) {
      if (k === "text") el.textContent = v;
      else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
      else if (v === true) el.setAttribute(k, "");
      else if (v !== false && v != null) el.setAttribute(k, v);
    }
    el.append(...children);
    return el;
  };

  // 受限 HTML：解析后按白名单重建；名单外的元素整个丢掉，属性一个都不带
  const restricted = (source, tags) => {
    const out = document.createDocumentFragment();
    const copy = (from, to) => {
      for (const node of from.childNodes) {
        if (node.nodeType === Node.TEXT_NODE) to.append(node.data);
        else if (node.nodeType === Node.ELEMENT_NODE && node.namespaceURI === "http://www.w3.org/1999/xhtml" &&
                 tags.has(node.localName)) {
          const el = document.createElement(node.localName);
          copy(node, el);
          to.append(el);
        }
      }
    };
    copy(new DOMParser().parseFromString(source, "text/html").body, out);
    return out;
  };

  // ---------- 四种预置组件 ----------
  const BLOCKS = {
    html: (b, tags) => h("div", {}, restricted(b.html, tags)),

    steps: (b, tags) => {
      const list = h("div", { "aria-live": "polite" });
      let at = 0;
      const button = h("button", { type: "button", onclick: () => show() });
      const show = () => {
        const s = b.steps[at++];
        list.append(h("div", { class: "step" }, h("b", { text: `第 ${at} 步　${s.title}` }), restricted(s.html, tags)));
        if (at < b.steps.length) button.textContent = `看下一步（还有 ${b.steps.length - at} 步）`;
        else button.remove();
      };
      show();
      return h("div", {}, list, button);
    },

    reveal: (b, tags) => h("details", {}, h("summary", { text: b.summary }), restricted(b.html, tags)),

    choice: (b, tags, ov) => {
      // 显示顺序由题目指纹决定：每次一样，但正确答案不会总排第一
      const seed = parseInt(b.item_hash.slice(0, 8), 16);
      const order = b.options.map((_, i) => i);
      for (let i = order.length - 1, r = seed; i > 0; i--, r = (r * 1103515245 + 12345) >>> 0) {
        const j = r % (i + 1);
        [order[i], order[j]] = [order[j], order[i]];
      }
      const name = `q-${b.item_hash}`;
      const radios = order.map((i) => h("input", { type: "radio", name, value: i, onchange: () => { submit.disabled = false; } }));
      const submit = h("button", { type: "submit", text: "交答案", disabled: true });
      const fb = h("p", { class: "fb", "aria-live": "polite" });
      const form = h("form", {},
        h("fieldset", {}, h("legend", { text: b.stem }),
          ...order.map((i, k) => h("label", {}, radios[k], h("span", { text: b.options[i].text })))),
        submit, fb);
      form.addEventListener("submit", (e) => {
        e.preventDefault();
        const picked = radios.find((r) => r.checked);
        if (!picked) return;
        const option = b.options[Number(picked.value)];
        fb.className = option.correct ? "fb ok" : "fb bad";
        fb.textContent = (option.correct ? "✓ " : "✗ ") + (option.feedback || (option.correct ? "答对了" : "再想想"));
        radios.forEach((r) => { r.disabled = true; });
        // 交给 events.js 记作答：只说哪份补充、哪道题、选了第几个，对错由后端按补充判
        document.dispatchEvent(new CustomEvent("wb:answer", { detail: { overlay_id: ov.id, item_hash: b.item_hash, option: Number(picked.value) } }));
        submit.remove();
        form.append(h("details", {}, h("summary", { text: "看解析" }), restricted(b.explanation, tags)));
      });
      return form;
    },
  };

  const shadow = (host, ...children) => {
    const root = host.attachShadow({ mode: "open" });
    root.append(h("style", { text: STYLE }), ...children);
    return host;
  };

  const card = (ov, tags) => shadow(h("wb-overlay", { "data-wb-id": ov.id }),
    h("aside", { class: "card", "aria-label": `学伴补充：${ov.title}` },
      h("div", { class: "top" }, h("span", { class: "tag", text: `学伴补充 · ${KIND[ov.kind] || "补充"}` }), h("h3", { text: ov.title })),
      h("p", { class: "why", text: `为什么给你看：${REASON[ov.trigger.reason] || "和你最近的学习有关"}` }),
      ...ov.blocks.filter((b) => BLOCKS[b.type]).map((b) => {
        const el = BLOCKS[b.type](b, tags, ov);
        el.classList.add("block");
        return el;
      }),
      h("p", { class: "src", text: `依据：${ov.sources.join("、")}` })));

  const bar = (hosts, skipped) => {
    let visible = !READING;
    let revealed = false;
    const recordReveal = () => {
      if (revealed) return;
      revealed = true;
      fetch("/api/events", { method: "POST", headers: { "Content-Type": "application/json", "X-Workbench": "1" },
        body: JSON.stringify({ page_id: PAGE, op: "overlay_reveal" }) }).catch(() => {});
    };
    const reveal = h("button", { type: "button", text: "有疑惑？展开补充", onclick: () => {
      visible = !visible;
      hosts.forEach((x) => { x.style.display = visible ? "" : "none"; });
      reveal.textContent = visible ? "收起补充" : "有疑惑？展开补充";
      if (visible) {
        recordReveal();
        setTimeout(() => hosts[0] && hosts[0].scrollIntoView({ behavior: "smooth", block: "start" }), 50);
      }
    } });
    const toggle = h("button", { type: "button", text: "隐藏", onclick: () => {
      visible = !visible;
      hosts.forEach((x) => { x.style.display = visible ? "" : "none"; });
      toggle.textContent = visible ? "隐藏" : "显示";
    } });
    const text = hosts.length ? `本页有 ${hosts.length} 份补充` : "本页没有补充";
    return shadow(h("wb-bar"), h("div", { class: "bar" }, h("a", { href: "/", text: "← 课程目录" }),
      h("span", { text: skipped ? `${text}，${skipped} 份没展示` : text }), ...(hosts.length ? [READING ? reveal : toggle] : [])));
  };

  const start = async () => {
    const load = async () => {
      const res = await fetch(`/api/pages/${encodeURIComponent(PAGE)}/overlays`);
      if (!res.ok) throw new Error(`取补充失败：${res.status}`);
      return res.json();
    };
    let data = await load();
    if (READING && !(data.overlays || []).length) {
      try {
        await fetch("/api/overlays/generate", { method: "POST", headers: { "Content-Type": "application/json", "X-Workbench": "1" },
          body: JSON.stringify({ page_id: PAGE }) });
        data = await load();
      } catch (e) { console.warn("阅读页补充没有生成成功，课件不受影响：", e); }
    }
    const { overlays, skipped, html_tags } = data;
    const tags = new Set(html_tags), hosts = [], last = new Map();
    for (const ov of overlays) {
      const node = document.querySelector(`[data-node-id="${window.CSS.escape(ov.node_id)}"]`);
      if (!node) { skipped.push({ id: ov.id, reasons: ["页面里没有这个节点"] }); continue; }
      const host = card(ov, tags);
      if (READING) host.style.display = "none";
      (last.get(ov.node_id) || node).after(host);
      last.set(ov.node_id, host);
      hosts.push(host);
    }
    if (skipped.length) console.info("没展示的补充", skipped);
    document.body.append(bar(hosts, skipped.length));
  };

  // 补充出错不能影响课件本身
  start().catch((e) => console.warn("补充没有加载成功，课件不受影响：", e));
})();
