// 上报与我的数据：登录课程服务（首次先改密）、选上报档位、预览本节报告再确认发出、看发件箱，导出或清空自己在课程服务上的数据。
// 页面拿不到 token；所有文字都按纯文字显示。
const HEADERS = { "X-Workbench": "1", "Content-Type": "application/json" };
const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids);
  return node;
};
const session = new URLSearchParams(location.search).get("session") || "";
const TIER = { standard: "标准", minimal: "最少" };
let me = {};

async function call(path, body, method) {
  const init = body === undefined && !method ? {} : { method: method || "POST", headers: HEADERS, body: JSON.stringify(body ?? {}) };
  const res = await fetch(`/api/${path}`, init);
  return { ok: res.ok, status: res.status, body: await res.json() };
}

const why = (r) => r.body.message || r.body.detail || `出错了（${r.status}）`;
const say = (id, text, bad = false) => $(id).replaceChildren(el("span", { className: bad ? "bad" : "ok", textContent: text }));

async function loadAccount() {
  const r = await call("account");
  me = r.body;
  const logged = me.logged_in && !me.expired;
  $("login").hidden = !me.hub || logged;
  $("password").hidden = !logged || !me.must_change_password;
  $("logout").hidden = !me.logged_in;
  $("who").textContent = !me.hub ? "还没配置课程服务地址（启动工作台时加 --hub），现在只能预览，确认的报告先存在本机。"
    : !me.logged_in ? "还没登录。用老师发的学号和初始密码登录。"
      : me.expired ? `${me.student_id} ${me.name}：登录已过期，请重新登录。`
        : `已登录：${me.student_id} ${me.name}` + (me.must_change_password ? "（还没改初始密码）" : "");
  for (const radio of $("tier").elements.tier) radio.checked = radio.value === (me.report.tier || "");
  $("tier-out").textContent = me.report.tier ? `你在 ${me.report.consent_at.slice(0, 10)} 选了“${TIER[me.report.tier]}”。` : "现在不上报。";
}

function brief(item) {
  const p = item.period, span = p.from === p.to ? p.from : `${p.from} 至 ${p.to}`;
  return `${item.session_id} · ${TIER[item.tier]}档 · ${span}`;
}

function showBox(box) {
  const last = box.last;
  const idle = !last || (!last.error && !last.sent && !last.rejected);
  $("last").textContent = idle ? `没发出去的报告会在${box.send_at}和每次打开工作台时自动补报。`
    : last.error ? `上次补报没发完：${last.error.message}` : `上次补报：发出 ${last.sent} 份，没被接收 ${last.rejected} 份。`;
  $("last").className = last && last.error ? "bad" : "";
  $("pending").replaceChildren(...box.pending.map((i) => {
    const undo = el("button", { type: "button", className: "ghost", textContent: "撤回" });
    undo.addEventListener("click", async () => {
      await call(`report/outbox/${encodeURIComponent(i.report_id)}`, undefined, "DELETE");
      showBox((await call("report")).body);
    });
    return el("li", {}, el("div", { className: "row" }, el("span", { textContent: brief(i) }), undo),
      ...(i.error ? [el("p", { className: "meta", textContent: `没发出去：${i.error}` })] : []));
  }));
  $("sent").replaceChildren(...box.sent.slice().reverse().map((i) => el("li", { textContent: `${brief(i)} · 发出于 ${i.done_at.slice(0, 10)}` })));
  $("rejected").replaceChildren(...box.rejected.map((i) => el("li", { textContent: `${brief(i)} · ${i.note}` })));
}

$("login").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = e.target.elements;
  const r = await call("account/login", { student_id: f.student_id.value, password: f.password.value });
  f.password.value = "";
  say("account-out", r.ok ? (r.body.must_change_password ? "登录了，请先改初始密码。" : "登录了。") : `没登录上：${why(r)}`, !r.ok);
  await loadAccount();
});

$("password").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = e.target.elements;
  if (f.new.value !== f.again.value) return say("account-out", "两次输的新密码不一样", true);
  const r = await call("account/password", { old_password: f.old.value, new_password: f.new.value });
  for (const k of ["old", "new", "again"]) f[k].value = "";
  say("account-out", r.ok ? "密码改好了，以后用新密码登录。" : `没改成：${why(r)}`, !r.ok);
  await loadAccount();
});

$("logout").addEventListener("click", async () => {
  await call("account/logout", {});
  say("account-out", "已退出。");
  await loadAccount();
});

$("tier").addEventListener("change", async (e) => {
  const r = await call("account/tier", { tier: e.target.value || null });
  if (!r.ok) say("tier-out", `没改成：${why(r)}`, true);
  await loadAccount();
});

$("preview").addEventListener("click", async () => {
  if (!session) return $("view").replaceChildren(el("p", { textContent: "从课程目录里某一节的“学完上报 →”进来。" }));
  const r = await call(`report/${encodeURIComponent(session)}/preview`, {});
  if (!r.ok) return $("view").replaceChildren(el("p", { className: "bad", textContent: why(r) }));
  const v = r.body, send = el("button", { type: "button", textContent: "确认，发出去" });
  send.addEventListener("click", async () => {
    send.disabled = true;
    const c = await call(`report/${encodeURIComponent(session)}/confirm`, { report_id: v.report_id });
    if (!c.ok) {
      send.disabled = false;
      return $("view").append(el("p", { className: "bad", textContent: why(c) }));
    }
    const sent = c.body.sent.some((i) => i.report_id === v.report_id);
    $("view").replaceChildren(el("p", { className: sent ? "ok" : "", textContent: sent ? "已发出。" : "已放进发件箱，连上课程服务后会自动补报。" }));
    showBox(c.body);
  });
  $("view").replaceChildren(el("p", { textContent: "下面就是会发出去的全部内容：" }), ...v.lines.map((t) => el("p", { textContent: t })),
    el("ul", {}, ...v.kps.map((k) => el("li", {}, el("b", { textContent: `${k.title}：` }), k.text))),
    el("p", { className: "meta", textContent: v.withheld }), el("div", { className: "actions" }, send));
});

$("flush").addEventListener("click", async () => showBox((await call("report/flush", {})).body));

$("export").addEventListener("click", async () => {
  const r = await call("account/export");
  if (!r.ok) return say("mine-out", `没导出来：${why(r)}`, true);
  const url = URL.createObjectURL(new Blob([JSON.stringify(r.body, null, 1)], { type: "application/json" }));
  el("a", { href: url, download: `课程服务上我的数据-${me.student_id}.json` }).click();
  URL.revokeObjectURL(url);
  say("mine-out", `已导出：${r.body.reports.length} 份报告、${r.body.issues.length} 条求助。`);
});

$("wipe").addEventListener("click", async () => {
  if (!confirm("清空你在课程服务上的全部报告和求助记录？账号保留，清空后不能恢复。")) return;
  const r = await call("account/delete-data", { confirm: true });
  say("mine-out", r.ok ? `已清空：${r.body.deleted.reports ?? 0} 份报告。` : `没清空：${why(r)}`, !r.ok);
});

$("report-title").textContent = session ? `本节报告 · ${session}` : "本节报告";
loadAccount().catch((e) => { $("who").textContent = `取不到账号状态：${e}`; });
call("report").then((r) => showBox(r.body));
