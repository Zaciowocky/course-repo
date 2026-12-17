// 演示按钮（--demo）：样例走的是真正的写入和删除接口，检查不通过时后端会拒绝并说明原因
const HEADERS = { "X-Workbench": "1", "Content-Type": "application/json" };
const add = (ov) => fetch("/api/overlays", { method: "POST", headers: HEADERS, body: JSON.stringify(ov) });
const bad = (ov) => ({ ...ov, id: `${ov.id.slice(0, -2)}99`, blocks: [
  { type: "html", covers: ov.targets, html: "<p onclick='x()'>点我</p><script>alert(1)</script>" }] });

const DEMO = {
  insert: { done: "已插入", run: (samples) => samples.map((s) => [s.id, () => add(s)]) },
  bad: { done: "已插入", run: ([s]) => [[bad(s).id, () => add(bad(s))]] },
  clear: { done: "已清掉", run: (samples) => samples.map((s) => [s.id,
    () => fetch(`/api/overlays/${s.page_id}/${s.id}`, { method: "DELETE", headers: HEADERS })]) },
};

async function run({ done, run: calls }) {
  const lines = [];
  for (const [id, call] of calls(await (await fetch("/api/demo/samples")).json())) {
    const res = await call(), body = await res.json();
    const li = document.createElement("li");
    li.className = res.ok ? "ok" : "bad";
    li.textContent = res.ok ? `${id} ${done}` : `${id} 没有成功：${(body.problems || [body.detail]).join("；")}`;
    lines.push(li);
  }
  document.getElementById("out").replaceChildren(...lines);
  await redraw();
}

// 重取首页：补充份数、课程版本、进度都跟着变
async function redraw() {
  const fresh = new DOMParser().parseFromString(await (await fetch("/")).text(), "text/html");
  for (const id of ["version", "home"]) document.getElementById(id).replaceWith(document.importNode(fresh.getElementById(id), true));
  liven();
}

// 缩略图：放映课件翻到上次那一张再显示；网页课件按 1200 宽排版后整体缩小
function peek() {
  const frame = document.querySelector(".peek iframe");
  if (!frame) return;
  if (frame.classList.contains("still")) {
    const fit = () => {
      const { width, height } = frame.parentElement.getBoundingClientRect();
      frame.style.transform = `scale(${width / 1200})`;
      frame.style.height = `${height / (width / 1200)}px`;
    };
    fit();
    new ResizeObserver(fit).observe(frame.parentElement);
    frame.classList.add("ready");
    return;
  }
  const at = Number(frame.dataset.at);
  addEventListener("message", (e) => {
    if (e.source === frame.contentWindow && e.data && e.data.type === "wb-slide" && e.data.at === at) frame.classList.add("ready");
  });
  const go = () => frame.contentWindow.postMessage({ type: "wb-to", at }, location.origin);
  frame.addEventListener("load", go);
  go();
}

// 进度条和目录互相指：指着哪一章，另一边的同一章也亮起来
function liven() {
  peek();
  const home = document.getElementById("home");
  const light = (e) => {
    const no = e.type === "mouseover" && e.target.closest("[data-no]")?.dataset.no;
    for (const x of home.querySelectorAll("[data-no]")) x.classList.toggle("lit", x.dataset.no === no);
  };
  home.addEventListener("mouseover", light);
  home.addEventListener("mouseleave", light);
}
liven();

for (const button of document.querySelectorAll("[data-demo]")) {
  button.addEventListener("click", () => run(DEMO[button.dataset.demo]));
}

// 课程版本（sync.py）：下载好的新版本在这里提示；有学到一半的课节就学完再换，学生也可以现在就换
const box = document.getElementById("course");
const when = (ts) => new Date(ts).toLocaleString("zh-CN", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit" });

function line(text, cls) {
  const p = document.createElement("p");
  p.textContent = text;
  if (cls) p.className = cls;
  return p;
}

function buttons(...specs) {
  const div = document.createElement("div");
  div.className = "actions";
  for (const [text, onClick, ghost] of specs) {
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = text;
    if (ghost) b.className = "ghost";
    b.addEventListener("click", onClick);
    div.append(b);
  }
  return div;
}

function render(s, ...notes) {
  const parts = [...notes];
  if (s.downloaded) {
    parts.push(line(`有新版本 ${s.downloaded}，已经下载好了${s.changelog ? `：${s.changelog}` : "。"}`));
    if (s.busy === null || s.busy.length) {
      const left = (s.busy || []).map((b) => `${b.session_id} 还没学完（即学即测做对 ${b.done}/${b.total}）`).join("；");
      parts.push(line(`${left || "学习记录一时打不开"}。学完以后再开工作台会自动换；现在就换的话，做过的记录都留着，没学的页按新版本显示。`, "meta"));
      parts.push(buttons(["学到一半也现在换", () => change(true), true]));
    } else {
      parts.push(line("现在没有学到一半的课节，下次开工作台会自动换，也可以现在换。", "meta"));
      parts.push(buttons(["现在换", () => change(false)]));
    }
  } else if (s.newer) {
    parts.push(line(`查到新版本 ${s.latest}，还没下载下来${s.problem ? `：${s.problem}` : "。"}`));
    parts.push(buttons(["再试一次", check, true]));
  } else {
    const how = s.problem ? `这次没查成：${s.problem}` : s.checked_at ? `已是最新（${when(s.checked_at)} 查过）` : "还没查过新版本";
    parts.push(line(`课程 v${s.current} · ${how}`, "meta"));
    parts.push(buttons(["再查一次", check, true]));
  }
  box.replaceChildren(...parts);
  box.classList.toggle("news", Boolean(s.downloaded || s.newer || notes.length));
  box.hidden = false;
}

async function check() {
  box.replaceChildren(line("正在查新版本……", "meta"));
  try {
    render(await (await fetch("/api/course/check", { method: "POST", headers: HEADERS })).json());
  } catch {
    render(await (await fetch("/api/course")).json(), line("工作台没有回应，过一会儿再试", "bad"));
  }
}

async function change(confirm) {
  box.replaceChildren(line("正在换版本……", "meta"));
  const res = await fetch("/api/course/switch", { method: "POST", headers: HEADERS, body: JSON.stringify({ confirm }) });
  const out = await res.json(), notes = [];
  if (res.ok) {
    const n = out.rebind || {};
    notes.push(line(`已换到 v${out.to}` + ("keep" in n ? `：补充挂回 ${n.keep}、待复核 ${n.review}、停用 ${n.disable}，画像里 ${n.kps_changed} 个知识点待复核` : "")
      + (n.failed ? "；补充和画像这次没对照完，下次开工作台再做" : ""), "ok"));
    if (out.warning) notes.push(line(out.warning, "bad"));
    await redraw();
  } else {
    notes.push(line(`没有换：${out.detail}`, "bad"));
  }
  render(await (await fetch("/api/course")).json(), ...notes);
}

(async () => {
  const s = await (await fetch("/api/course")).json();
  if (!s.enabled) return;                       // 开发时课程包就是工作台所在的仓库：不提示
  render(s);
  if (s.stale) await check();
})();
