// 今日复习：列出今天到期的错题，点“开始”请学伴出变式题，交答案后由后端判对错并换盒。
// 页面只拿到题干和选项，正确答案和讲解在交答案后才由后端给出；所有文字都按纯文字显示。
const HEADERS = { "X-Workbench": "1", "Content-Type": "application/json" };
const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids);
  return node;
};
const date = (ts) => new Date(ts).toLocaleDateString("zh-CN", { month: "long", day: "numeric" });

// 取今天的复习；list 为 false 时只更新上面那行统计（做完一道后用，不打乱正在看的结果）
async function load(list = true) {
  const res = await fetch("/api/reviews");
  const body = await res.json();
  if (!res.ok) {
    $("summary").textContent = `复习列表取不到：${body.message || body.detail}`;
    return;
  }
  const { items, done_today: done } = body;
  $("summary").textContent = items.length ? `今天还要复习 ${items.length} 道（已做 ${done} 道，每天最多 5 道）`
    : done ? `今天的 ${done} 道都做完了` : "今天没有要复习的错题";
  if (list) $("items").replaceChildren(...items.map(row));
}

function row(m) {
  const box = el("div", { className: "quiz" });
  const start = el("button", { type: "button", textContent: m.ready ? "继续" : "开始" });
  start.addEventListener("click", () => ask(m, box, start));
  const note = `第 ${m.box} 盒` + (m.misconception ? ` · 当时错在：${m.misconception.name || m.misconception.code}` : "");
  return el("li", {}, el("div", { className: "row" }, el("b", { textContent: m.kp_title || m.kp_id }),
    el("span", { className: "meta", textContent: note }), start), box);
}

async function ask(m, box, start) {
  start.disabled = true;
  box.replaceChildren(el("p", { className: "meta", textContent: "学伴在出题……" }));
  const res = await fetch(`/api/reviews/${m.mistake_id}/variant`, { method: "POST", headers: HEADERS });
  const q = await res.json();
  if (!res.ok) {
    start.disabled = false;
    const why = res.status === 503 ? "学伴还没接入，暂时出不了变式题" : res.status === 404 ? "这道题今天不用复习了" : "这次没出好题，过一会儿再点一次";
    box.replaceChildren(el("p", { className: "bad", textContent: why }));
    return;
  }
  start.remove();
  const submit = el("button", { type: "submit", textContent: "交答案", disabled: true });
  const radios = q.options.map((o) => el("input", { type: "radio", name: `r-${m.mistake_id}`, value: o.i }));
  radios.forEach((r) => r.addEventListener("change", () => { submit.disabled = false; }));
  const result = el("div");
  result.setAttribute("aria-live", "polite");
  const form = el("form", {}, el("fieldset", {}, el("legend", { textContent: q.stem }),
    ...q.options.map((o, k) => el("label", {}, radios[k], el("span", { textContent: o.text })))), submit, result);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const picked = radios.find((r) => r.checked);
    if (!picked) return;
    submit.disabled = true;
    const r = await fetch(`/api/reviews/${m.mistake_id}/answer`, {
      method: "POST", headers: HEADERS, body: JSON.stringify({ item_hash: q.item_hash, option: Number(picked.value) }),
    });
    const out = await r.json();
    if (!r.ok) {
      submit.disabled = false;
      result.replaceChildren(el("p", { className: "bad", textContent: `没交上：${out.detail || out.message}` }));
      return;
    }
    radios.forEach((x) => { x.disabled = true; });
    submit.remove();
    const ok = out.result === "correct";
    const right = q.options.find((o) => o.i === out.correct_option).text;
    const next = out.mistake.status === "mastered" ? "这道题已经掌握了，以后不再复习"
      : `下次复习：${date(out.mistake.next_review_at)}（第 ${out.mistake.box} 盒）`;
    result.replaceChildren(
      el("p", { className: ok ? "ok" : "bad", textContent: (ok ? "✓ " : "✗ ") + (out.feedback || (ok ? "答对了" : "再想想")) }),
      ...(ok ? [] : [el("p", { textContent: `正确答案：${right}` })]),
      el("p", { textContent: out.explanation }), el("p", { className: "meta", textContent: next }));
    load(false);
  });
  box.replaceChildren(form);
}

load().catch((e) => { $("summary").textContent = `复习列表取不到：${e}`; });
