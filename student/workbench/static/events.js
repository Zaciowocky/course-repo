// 工作台注入到课件页末尾的第二个脚本：把进页、离页、作答记进本机 learner.db（POST /api/events）。
// 只发页面 ID、操作、活动 ID、对错、误区编码和停留秒数；知识点、课节、课程版本由后端按课程清单补上。
// 作答来自课件判分后派发的 course:answer（约定见 tools/page_skeleton.md），以及 overlay.js 派发的补充练习 wb:answer。
// 记录失败不影响课件。
(() => {
  const PAGE = document.currentScript.dataset.wbPage;

  const send = (event, keepalive = false) =>
    fetch("/api/events", {
      method: "POST", keepalive,
      headers: { "Content-Type": "application/json", "X-Workbench": "1" },
      body: JSON.stringify({ page_id: PAGE, ...event }),
    }).then((r) => { if (!r.ok) console.warn("学习记录没写进去：", r.status); })
      .catch((e) => console.warn("学习记录没写进去，课件不受影响：", e));

  // 停留时长只算页面在前台的时间：切到别的标签页、最小化都不算
  let visibleMs = 0, since = null, inside = false;
  const pause = () => { if (since !== null) { visibleMs += Date.now() - since; since = null; } };
  const resume = () => { if (since === null && document.visibilityState === "visible") since = Date.now(); };

  const enter = () => {
    inside = true;
    visibleMs = 0;
    since = null;
    resume();
    send({ op: "page_enter" });
  };
  const leave = () => {
    if (!inside) return;
    inside = false;
    pause();
    send({ op: "page_leave", duration_s: Math.round(visibleMs / 1000) }, true);   // 页面关掉后请求也要发出去
  };

  document.addEventListener("visibilitychange", () => (document.visibilityState === "visible" ? resume() : pause()));
  window.addEventListener("pagehide", leave);
  window.addEventListener("pageshow", (e) => { if (e.persisted) enter(); });    // 从浏览器缓存里退回来，算重新进页

  document.addEventListener("course:answer", (e) => {
    const d = e.detail || {};
    if (typeof d.result !== "boolean") return console.warn("course:answer 少了 result（布尔）", d);
    send({ op: "answer", activity_id: d.activity_id, result: d.result ? "correct" : "incorrect",
           ...(d.result ? {} : { misconception: d.misconception || "other" }) });
  });

  document.addEventListener("wb:answer", (e) => {
    const { overlay_id, item_hash, option } = e.detail || {};
    send({ op: "answer", overlay_id, item_hash, option });
  });

  enter();
})();
