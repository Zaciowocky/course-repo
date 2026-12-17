"""学伴回答的排版（static/answer.js）：用 Node 跑，配一个只会拼字符串的假 document；没装 Node 就跳过。"""
import json
import pathlib
import shutil
import subprocess

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "static" / "answer.js"
FAKE = """
const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;");
const node = (tag) => ({ tagName: tag && tag.toUpperCase(), childNodes: [],
  append(...kids) { this.childNodes.push(...kids); },
  html() { const t = this.tagName && this.tagName.toLowerCase(), b = this.childNodes.map((k) => k.html ? k.html() : esc(k)).join("");
    return !t ? b : t === "br" ? "<br>" : `<${t}${this.start > 1 ? ` start=${this.start}` : ""}>${b}</${t}>`; } });
globalThis.window = {};
globalThis.document = { createElement: node, createDocumentFragment: () => node("") };
"""

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="没装 Node")


def show(text):
    code = f"{FAKE}\n{SCRIPT.read_text(encoding='utf8')}\nprocess.stdout.write(window.wbAnswer({json.dumps(text)}).html());"
    return subprocess.run(["node", "-"], input=code.encode(), capture_output=True, check=True).stdout.decode("utf8")


@pytest.mark.parametrize("text,html", [
    ("先想清楚。\n再往下看。\n\n第二段", "<p>先想清楚。<br>再往下看。</p><p>第二段</p>"),
    ("作用是**筛选**，用 `top_k` 控制", "<p>作用是<strong>筛选</strong>，用 <code>top_k</code> 控制</p>"),
    ("大致这样：\n```python\nif a < b:\n    x = \"**\"\n```\n完", '<p>大致这样：</p><pre><code>if a &lt; b:\n    x = "**"</code></pre><p>完</p>'),
    ("- 甲\n- **乙**", "<ul><li>甲</li><li><strong>乙</strong></li></ul>"),
    ("1. 甲\n\n2. 乙\n说明\n3. 丙", "<ol><li>甲</li><li>乙</li></ol><p>说明</p><ol start=3><li>丙</li></ol>"),
    ("### 要点", "<p><strong>要点</strong></p>"),
])
def test_common_markdown(text, html):
    assert show(text) == html


def test_half_received_answer_still_shows():
    """回答一段段来：代码块还没收完也按代码显示，加粗还没收完先按原样。"""
    assert show("看代码：\n```python\nhits = 1") == "<p>看代码：</p><pre><code>hits = 1</code></pre>"
    assert show("这叫**检") == "<p>这叫**检</p>"
    assert show("") == ""


def test_html_in_answers_is_only_text():
    assert show("<img src=x onerror=alert(1)> **<b>**") == "<p>&lt;img src=x onerror=alert(1)> <strong>&lt;b></strong></p>"


def test_plain_symbols_are_kept():
    assert show("2 * 3 * 4，权重 -0.5，3.5 倍") == "<p>2 * 3 * 4，权重 -0.5，3.5 倍</p>"
