// 学伴回答的排版：把模型常用的几种 Markdown 写法（代码块、行内代码、加粗、列表、标题）变成页面元素。放映页和“问学伴”面板共用。
// 只用 textContent 和 createElement 拼，回答里的 HTML 一律当文字显示。回答是一段段来的，没收完的代码块先按代码显示。
window.wbAnswer = (text) => {
  const el = (tag, ...kids) => {
    const node = document.createElement(tag);
    node.append(...kids);
    return node;
  };
  const inline = (line) => line.split(/(`[^`]+`|\*\*[^*]+\*\*)/).filter(Boolean).map((part) => {
    if (part.length > 2 && part.startsWith("`") && part.endsWith("`")) return el("code", part.slice(1, -1));
    if (part.length > 4 && part.startsWith("**") && part.endsWith("**")) return el("strong", ...inline(part.slice(2, -2)));
    return part;
  });
  const out = document.createDocumentFragment();
  let code = null, list = null, para = null;
  const close = () => { list = para = null; };
  for (const line of text.split("\n")) {
    if (/^\s*```/.test(line)) {
      close();
      code = code ? null : el("code");
      if (code) out.append(el("pre", code));
      continue;
    }
    if (code) {
      code.append((code.childNodes.length ? "\n" : "") + line);
      continue;
    }
    const item = /^\s*(?:[-*•]|(\d+)[.)、])\s+(.*)$/.exec(line);
    const head = /^\s*#{1,6}\s+(.*)$/.exec(line);
    if (item) {
      const tag = item[1] ? "OL" : "UL";
      if (!list || list.tagName !== tag) {
        list = el(tag);
        if (item[1]) list.start = Number(item[1]);
        out.append(list);
      }
      para = null;
      list.append(el("li", ...inline(item[2])));
    } else if (head) {
      close();
      out.append(el("p", el("strong", ...inline(head[1]))));
    } else if (line.trim()) {
      list = null;
      if (para) para.append(el("br"), ...inline(line));
      else out.append(para = el("p", ...inline(line)));
    } else {
      para = null;                             // 空行：另起一段；列表中间的空行不打断编号
    }
  }
  return out;
};
