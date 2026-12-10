// 我的记录：初问卷、学伴对各知识点的判断（可更正）、四类记忆（可删）。数据都在本机 learner.db。
// 验证题只拿到题干和选项，判分在后端；所有文字都按纯文字显示。
const HEADERS = { "X-Workbench": "1", "Content-Type": "application/json" };
const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids);
  return node;
};
const GOAL = { pass: "通过考核", understand: "弄懂原理", build: "能动手做出来" };
const DEPTH = { overview: "知道个大概", standard: "标准", deep: "深入细节" };
const PACE = { slow: "慢一点", normal: "正常", fast: "快一点" };
const LEVEL = { 0: "没学过", 1: "听说过", 2: "用过", 3: "熟练" };
const PENDING = { few_evidence: "做的题还少，这个判断先不作数", correction: "你说其实会了，做完验证题再定",
  kp_changed: "课程改版了，再做一题确认" };
const STATE_NAME = { unseen: "未接触", gap: "有缺口", partial: "初步掌握", transfer: "可迁移" };
const NAMES = { mistakes: "错题本", qa: "问过的问题", strategies: "讲法记录", sessions: "每节课的小结" };
const day = (ts) => (ts ? new Date(ts).toLocaleDateString("zh-CN", { month: "long", day: "numeric" }) : "");
const short = (s, n = 60) => (s.length > n ? `${s.slice(0, n)}…` : s);
const why = (b) => b.message || (typeof b.detail === "string" ? b.detail : "格式不对");
let me = null;
let title = {};

async function post(url, body) {
  const res = await fetch(url, { method: "POST", headers: HEADERS, body: JSON.stringify(body || {}) });
  return [res, await res.json()];
}

// 取全部记录；only 给了就只重画那几块（做验证题时不打乱正在看的结果）
async function load(only = ["profile", "kps", "memories"]) {
  const res = await fetch("/api/me");
  const body = await res.json();
  if (!res.ok) {
    $("summary").textContent = `记录取不到：${why(body)}`;
    return;
  }
  me = body;
  title = Object.fromEntries(me.kps.map((k) => [k.kp_id, k.title]));
  const seen = me.kps.filter((k) => k.seen).length;
  $("summary").textContent = `学过 ${seen} / ${me.kps.length} 个知识点，错题 ${me.memories.mistakes.length} 道`;
  if (only.includes("profile")) profile();
  if (only.includes("kps")) $("kps").replaceChildren(...me.kps.map(kpRow));
  if (only.includes("memories")) memories();
}

function select(choices, value) {
  return el("select", {}, el("option", { value: "", textContent: "还没选" }),
    ...Object.entries(choices).map(([v, t]) => el("option", { value: v, textContent: t, selected: String(value) === v })));
}

function profile() {
  const p = me.profile;
  const field = (label, input) => el("label", {}, el("span", { textContent: label }), input);
  const goal = select(GOAL, p.goal);
  const depth = select(DEPTH, p.depth);
  const pace = select(PACE, p.pace);
  const minutes = el("input", { type: "number", min: 1, max: 600, value: p.minutes_per_sitting ?? "", style: "width: 6em" });
  const prefs = Object.entries(me.kinds).map(([v, t]) => [v, el("input", { type: "checkbox", checked: p.explain_pref.includes(v) }), t]);
  const prior = Object.entries(me.domains).map(([v, t]) => [v, select(LEVEL, p.prior_self[v] ?? ""), t]);
  const done = el("span", { className: "meta" });
  done.setAttribute("aria-live", "polite");
  const form = $("profile");
  form.replaceChildren(field("学这门课是为了", goal), field("想学多深", depth), field("节奏", pace),
    field("每次能学（分钟）", minutes),
    el("fieldset", {}, el("legend", { textContent: "喜欢的讲法（可多选）" }),
      ...prefs.map(([, box, t]) => el("label", {}, box, el("span", { textContent: t })))),
    el("fieldset", {}, el("legend", { textContent: "这些以前学过多少" }), ...prior.map(([, s, t]) => field(t, s))),
    el("p", {}, el("button", { type: "submit", textContent: "保存" }), " ", done));
  form.onsubmit = async (e) => {
    e.preventDefault();
    const body = { goal: goal.value || null, depth: depth.value || null, pace: pace.value || null,
      minutes_per_sitting: minutes.value ? Number(minutes.value) : null,
      explain_pref: prefs.filter(([, box]) => box.checked).map(([v]) => v),
      prior_self: Object.fromEntries(prior.filter(([, s]) => s.value).map(([v, s]) => [v, Number(s.value)])) };
    const [res, out] = await post("/api/me/profile", body);
    done.className = res.ok ? "ok" : "bad";
    done.textContent = res.ok ? "已保存" : `没存上：${why(out)}`;
  };
}

function kpRow(k) {
  const state = !k.seen ? "还没学过" : k.state === "unseen" ? `做过 ${k.evidence_count} 题，还定不了档`
    : `${k.state_name} · 掌握度 ${Math.round(k.p_mastery * 100)}%`;
  const box = el("div", { className: "quiz" });
  const li = el("li", {}, el("div", { className: "row" }, el("b", { textContent: k.title }),
    el("span", { className: "meta", textContent: `${k.session}${k.core ? "" : " · 选修"} · ${state}` })));
  if (k.misconceptions.length) {
    li.append(el("p", { className: "meta", textContent: "容易错在：" + k.misconceptions.map((m) => `${m.name}（${m.count} 次）`).join("；") }));
  }
  if (k.seen && k.state !== "unseen" && PENDING[k.pending_reason]) li.append(el("p", { className: "meta", textContent: PENDING[k.pending_reason] }));
  li.append(box);
  if (k.correction && k.correction.direction === "higher") {
    if (k.question) quiz(k, k.question, box);
    else retry(k, box, "验证题还没出");
  } else if (k.seen) {
    const higher = el("button", { type: "button", className: "ghost small", textContent: "我其实会了" });
    const lower = el("button", { type: "button", className: "ghost small", textContent: "我其实没懂" });
    const acts = el("span", { className: "actions" }, higher, lower);
    higher.onclick = () => ask(k, "higher", box, acts);
    lower.onclick = () => ask(k, "lower", box, acts);
    li.querySelector(".row").append(acts);
  }
  return li;
}

// 发起更正：先问一句理由（可不写，只存本机），确定后才发
function ask(k, direction, box, acts) {
  const reason = el("input", { type: "text", maxLength: 200, placeholder: "理由（可不写，只存在本机）", style: "flex: 1" });
  const ok = el("button", { type: "button", className: "small",
    textContent: direction === "higher" ? "确定，出验证题" : "确定，改成没懂" });
  const cancel = el("button", { type: "button", className: "ghost small", textContent: "算了" });
  cancel.onclick = () => box.replaceChildren();
  ok.onclick = async () => {
    ok.disabled = true;
    acts.hidden = true;
    box.replaceChildren(el("p", { className: "meta", textContent: direction === "higher" ? "学伴在出验证题……" : "正在改……" }));
    const [res, out] = await post("/api/me/corrections", { kp_id: k.kp_id, direction, ...(reason.value.trim() ? { reason: reason.value.trim() } : {}) });
    if (!res.ok) {
      box.replaceChildren(el("p", { className: "bad", textContent: `没改成：${why(out)}` }));
      acts.hidden = false;
      return;
    }
    if (direction === "lower") return load(["kps"]);
    if (out.question) quiz(k, out.question, box);
    else retry(k, box, out.problems.join("；").replace(/^tutor: /, ""));
  };
  box.replaceChildren(el("div", { className: "form" }, reason, ok, cancel));
}

function retry(k, box, note) {
  const again = el("button", { type: "button", className: "small", textContent: "出验证题" });
  again.onclick = async () => {
    again.disabled = true;
    const [res, out] = await post(`/api/me/corrections/${k.kp_id}/probe`);
    if (res.ok && out.question) quiz(k, out.question, box);
    else retry(k, box, res.ok ? out.problems.join("；").replace(/^tutor: /, "") : why(out));
  };
  box.replaceChildren(el("p", { className: "meta" }, `${note} `, again));
}

function quiz(k, q, box) {
  const submit = el("button", { type: "submit", textContent: "交答案", disabled: true });
  const radios = q.options.map((o) => el("input", { type: "radio", name: `c-${k.kp_id}`, value: o.i }));
  radios.forEach((r) => r.addEventListener("change", () => { submit.disabled = false; }));
  const result = el("div");
  result.setAttribute("aria-live", "polite");
  const form = el("form", {}, el("p", { className: "meta", textContent: "验证题：自己做，做对了算进判断" }),
    el("fieldset", {}, el("legend", { textContent: q.stem }),
      ...q.options.map((o, i) => el("label", {}, radios[i], el("span", { textContent: o.text })))), submit, result);
  form.onsubmit = async (e) => {
    e.preventDefault();
    const picked = radios.find((r) => r.checked);
    if (!picked) return;
    submit.disabled = true;
    const [res, out] = await post(`/api/me/corrections/${k.kp_id}/answer`, { item_hash: q.item_hash, option: Number(picked.value) });
    if (!res.ok) {
      submit.disabled = false;
      result.replaceChildren(el("p", { className: "bad", textContent: `没交上：${why(out)}` }));
      return;
    }
    radios.forEach((x) => { x.disabled = true; });
    submit.remove();
    const right = out.result === "correct";
    const answer = q.options.find((o) => o.i === out.correct_option).text;
    const now = `现在是“${STATE_NAME[out.kp_state.state]}”，掌握度 ${Math.round(out.kp_state.p_mastery * 100)}%`;
    const after = out.status === "accepted" ? `这道题算进了判断，${now}；接着做对会继续往上走` : `更正没有采纳，这题记进了错题本；${now}`;
    result.replaceChildren(
      el("p", { className: right ? "ok" : "bad", textContent: (right ? "✓ " : "✗ ") + (out.feedback || (right ? "答对了" : "不对")) }),
      ...(right ? [] : [el("p", { textContent: `正确答案：${answer}` })]),
      el("p", { textContent: out.explanation }), el("p", { className: "meta", textContent: after }));
    load(["memories"]);
  };
  box.replaceChildren(form);
}

// 删除按钮点两次才删：第一次变成“再点一次”，4 秒内不点就复原
function remove(text, body) {
  const b = el("button", { type: "button", className: "ghost small", textContent: text });
  let armed = false;
  b.onclick = async () => {
    if (!armed) {
      armed = true;
      b.textContent = "再点一次，删了找不回";
      setTimeout(() => { armed = false; b.textContent = text; }, 4000);
      return;
    }
    b.disabled = true;
    const [res, out] = await post("/api/me/forget", body);
    if (!res.ok) {
      b.disabled = false;
      b.textContent = `没删掉：${why(out)}`;
      return;
    }
    load(body.kind === "mistakes" ? ["kps", "memories"] : ["memories"]);
  };
  return b;
}

const SHOW = {
  mistakes: (m) => [`${title[m.kp_id] || m.kp_id}：${short(m.stem_snapshot.split("\n")[0])}`,
    [`${day(m.first_wrong_at)}做错${m.wrong_count > 1 ? `（共 ${m.wrong_count} 次）` : ""}`, m.student_answer && `你选的：${m.student_answer}`,
      m.status === "mastered" ? "已掌握" : `第 ${m.box} 盒，${day(m.next_review_at)}复习`].filter(Boolean).join(" · ")],
  qa: (m) => [m.question_summary, [m.answer_summary, m.question_raw && `原问题：${m.question_raw}`].filter(Boolean).join(" · ")],
  strategies: (m) => [`${title[m.kp_id] || m.kp_id} · 用${me.kinds[m.kind] || m.kind}讲`,
    `用过 ${m.used_count} 次，之后自己答对 ${m.success_after} 次${m.rating_up || m.rating_down ? `，说有用 ${m.rating_up} 次、没用 ${m.rating_down} 次` : ""}`],
  sessions: (m) => [`${m.session_id} · ${day(m.started_at)}`, [m.stuck_summary && `还卡在：${m.stuck_summary}`, ...m.todo].filter(Boolean).join(" · ")],
};

function memories() {
  $("memories").replaceChildren(...Object.entries(NAMES).flatMap(([kind, name]) => {
    const rows = me.memories[kind];
    const head = el("h3", { textContent: `${name}（${rows.length}）` });
    if (rows.length > 1) head.append(" ", remove("全部删除", { kind }));
    const list = rows.length ? el("ul", { className: "mem" }, ...rows.map((m) => {
      const [main, meta] = SHOW[kind](m);
      const key = kind === "strategies" ? `${m.kp_id}/${m.kind}` : m.id;
      const buttons = el("span", { className: "actions" }, remove("删除", { kind, key }));
      if (kind === "qa" && m.question_raw) buttons.prepend(remove("只删原问题", { kind, key, raw_only: true }));
      return el("li", {}, el("div", { className: "row" }, el("span", { textContent: main }), buttons),
        ...(meta ? [el("p", { className: "meta", textContent: meta })] : []));
    })) : el("p", { className: "meta", textContent: "还没有" });
    return [head, list];
  }));
}

load();
