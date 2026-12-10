// 课前 warm-up：开课前用几道诊断题看看要用到的旧知识还会不会，按结果直接学、先补一补，或者再做一道题分清楚。
// 页面只拿到题干和选项；对错、讲解和下一步去哪都由后端判定后给出。所有文字都按纯文字显示。
const HEADERS = { "X-Workbench": "1", "Content-Type": "application/json" };
const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids);
  return node;
};
const session = new URLSearchParams(location.search).get("session") || "";
const BRANCH = { direct: "直接进核心", remedial: "插短补习", diagnostic: "先做区分性诊断", skipped: "跳过了 warm-up" };
const shown = new Set();               // 已经摆在页面上的题，刷新状态时不重摆

async function call(path, body) {
  const init = body === undefined ? {} : { method: "POST", headers: HEADERS, body: JSON.stringify(body) };
  const res = await fetch(`/api/warmup/${encodeURIComponent(session)}${path}`, init);
  return { ok: res.ok, status: res.status, body: await res.json() };
}

function show(w) {
  $("title").textContent = `课前 warm-up · ${w.session_id}`;
  $("start").hidden = w.status !== "new";
  $("skip").hidden = w.status === "done";
  if (w.status === "new") $("summary").textContent = "开始这一课节前，先做 1—3 道小题，看看要用到的旧知识还记不记得。";
  if (w.status === "asking") {
    $("summary").textContent = w.layer === 2 ? "有题没答对。再做一道换个角度的题，分清是一时失误还是真没掌握。"
      : `先做这 ${w.questions.length} 道小题（做完前随时可以跳过）。`;
  }
  for (const q of w.questions || []) {
    if (!shown.has(q.item_hash)) {
      shown.add(q.item_hash);
      $("qs").append(quiz(q));
    }
  }
  if (w.status !== "done") return;
  $("summary").textContent = `分流结果：${BRANCH[w.branch]}`;
  const core = el("a", { href: w.core.url, textContent: "开始学这一课节 →" });
  if (w.next === "remedial") {
    $("next").replaceChildren(el("p", { textContent: "先花几分钟补一下这些旧知识：" }),
      el("ul", {}, ...w.remedial.map((r) => el("li", {}, el("a", { href: r.url, textContent: r.kp_title })))),
      el("p", {}, "补完从这里接着学：", core));
    return;
  }
  const direct = w.results.length ? "要用到的旧知识都没问题。" : "不用做题：这一课节用不到前面的知识，或者你已经确认会了。";
  const why = { direct, diagnostic: "刚才那道是一时失误，不用补。", skipped: "" }[w.branch];
  $("next").replaceChildren(el("p", {}, why, core));
}

function quiz(q) {
  const submit = el("button", { type: "submit", textContent: "交答案", disabled: true });
  const radios = q.options.map((o) => el("input", { type: "radio", name: `r-${q.item_hash}`, value: o.i }));
  radios.forEach((r) => r.addEventListener("change", () => { submit.disabled = false; }));
  const result = el("div");
  result.setAttribute("aria-live", "polite");
  const form = el("form", { className: "quiz" }, el("fieldset", {}, el("legend", { textContent: q.stem }),
    ...q.options.map((o, k) => el("label", {}, radios[k], el("span", { textContent: o.text })))), submit, result);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const picked = radios.find((r) => r.checked);
    if (!picked) return;
    submit.disabled = true;
    const r = await call("/answer", { item_hash: q.item_hash, option: Number(picked.value) });
    if (!r.ok) {
      submit.disabled = false;
      result.replaceChildren(el("p", { className: "bad", textContent: `没交上：${r.body.detail || r.body.message}` }));
      return;
    }
    radios.forEach((x) => { x.disabled = true; });
    submit.remove();
    const out = r.body, ok = out.result === "correct";
    const right = q.options.find((o) => o.i === out.correct_option).text;
    result.replaceChildren(
      el("p", { className: ok ? "ok" : "bad", textContent: (ok ? "✓ " : "✗ ") + (out.feedback || (ok ? "答对了" : "再想想")) }),
      ...(ok ? [] : [el("p", { textContent: `正确答案：${right}` })]), el("p", { textContent: out.explanation }));
    show(out.warmup);
  });
  return el("li", {}, el("div", { className: "row" }, el("b", { textContent: q.kp_title })), form);
}

$("start").addEventListener("click", async () => {
  $("start").disabled = true;
  $("summary").textContent = "学伴在出题……";
  const r = await call("/start", {});
  $("start").disabled = false;
  if (r.ok) return show(r.body);
  $("summary").textContent = r.status === 503 ? "学伴还没接入，现在出不了诊断题，可以先跳过。"
    : r.status === 404 ? "没有这一课节。" : "这次没出好题，过一会儿再点一次，或者先跳过。";
});

$("skip").addEventListener("click", async () => {
  const r = await call("/skip", {});
  if (r.ok) show(r.body);
  else $("summary").textContent = `没跳过：${r.body.detail || r.body.message}`;
});

call("").then((r) => {
  if (r.ok) show(r.body);
  else $("summary").textContent = r.status === 404 ? "没有这一课节，回课程目录重新选。" : `warm-up 取不到：${r.body.detail || r.body.message}`;
}).catch((e) => { $("summary").textContent = `warm-up 取不到：${e}`; });
