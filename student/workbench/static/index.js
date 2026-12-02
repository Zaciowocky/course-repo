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
  // 刷新目录上的“几份补充”
  const fresh = new DOMParser().parseFromString(await (await fetch("/")).text(), "text/html");
  document.getElementById("pages").replaceWith(document.importNode(fresh.getElementById("pages"), true));
}

for (const button of document.querySelectorAll("[data-demo]")) {
  button.addEventListener("click", () => run(DEMO[button.dataset.demo]));
}
