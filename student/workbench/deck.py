"""放映模式（docs/deck-mode.md，草案 v0.1）：学生在工作台里像看 PPT 一样一页页看课件。

- 课件是一个按 s-push-v1 约定写的 deck.html（S.push({p, d, h}) 登记幻灯片，带 #pN 深链接和 deck-page 消息）；
  每个 PG 页的外壳页里用 <iframe src="...deck.html#pN"> 指向第 N 张。清单还没有 deck / slide 字段之前，从外壳页里认出来。
- 工作台送出 deck 时，在播放器启动前插一段脚本：给每张幻灯片标上 PG 页，按锚点把学伴插页（insert_slide）插进去；
  末尾再加一段，翻页时把当前这张是哪一页 / 哪份插页告诉外层放映页。磁盘上的 deck 文件不变。
- 预生成：进课节时先给每个知识点按档位准备插页，再按页准备“这页不懂”的题包（explain_pack），规则在
  contracts/state-gate.yaml 的 deck_pregen；生成、复用、写入前检查都走 generate.py。
"""
import functools
import html
import json
import pathlib
import re

import check_overlay as co

IFRAME = re.compile(r"<iframe[^>]*\ssrc=\"([^\"#]+\.html)#p(\d+)\"", re.I)
SLIDE = re.compile(r"S\.push\(\{p:(-?\d+)(?:,d:1)?,h:`(.*?)`\}\);", re.S)
ENGINE = re.compile(r"<script>(?=[^<]*?/\*\s*=+\s*引擎)|<script>(?=(?:(?!</script>).)*?function show\()", re.S)
TAGS = re.compile(r"<[^>]+>")


class Deck:
    """一门课的放映信息：deck 文件、每个 PG 页对应第几张、每张的纯文字。"""

    def __init__(self, course, file, slides):
        self.course, self.file, self.slides = course, file, slides          # slides：PG 页 → 第几张（从 1 数）
        self.order = sorted(slides, key=slides.get)
        self.pages = {n: pid for pid, n in slides.items()}

    @functools.cached_property
    def source(self):
        return (self.course.root / self.file).read_text(encoding="utf8")

    @functools.cached_property
    def texts(self):
        """每张幻灯片的纯文字（给学伴出题用），按张序。"""
        out = []
        for _, h in SLIDE.findall(self.source):
            text = html.unescape(TAGS.sub(" ", re.sub(r"<(script|style)\b.*?</\1>", " ", h, flags=re.S)))
            out.append(re.sub(r"\s+", " ", text).strip())
        return out

    def text(self, page_id):
        n = self.slides.get(page_id)
        return self.texts[n - 1][:6000] if n and n <= len(self.texts) else ""

    def page_hash(self, page_id):
        """这一页幻灯片纯文字的指纹：老师改了字，指纹就变，旧的插页和题包不再展示。"""
        n = self.slides.get(page_id)
        return co._hash(self.texts[n - 1] if n and n <= len(self.texts) else "")

    def first_pages(self):
        """每个知识点在课件里最早出现的那一页：插页挂在它后面。"""
        seen = {}
        for pid in self.order:
            seen.setdefault(self.course.pages[pid]["kp"], pid)
        return seen


def find(course):
    """认出课程的 deck：清单里写了 deck / slide 就用清单，否则看外壳页的 iframe。不是放映课件返回 None。"""
    if "_wb_deck" not in vars(course):           # 同一个课程对象只认一次（工作台按文件修改时间缓存课程对象）
        course._wb_deck = _find(course)
    return course._wb_deck


def _find(course):
    manifest = co._yaml(course.root / "materials/manifest.yaml")
    if isinstance(manifest.get("deck"), dict) and all("slide" in p for p in manifest["pages"]):
        return Deck(course, manifest["deck"]["file"], {p["id"]: p["slide"] for p in manifest["pages"]})
    files, slides = set(), {}
    for pid, page in course.pages.items():
        path = course.root / page["file"]
        m = IFRAME.search(path.read_text(encoding="utf8"))
        if not m:
            return None
        target = (path.parent / m.group(1)).resolve()
        if not target.is_relative_to(course.root.resolve()) or not target.is_file():
            return None
        files.add(target.relative_to(course.root.resolve()).as_posix())
        slides[pid] = int(m.group(2))
    if len(files) != 1 or len(set(slides.values())) != len(slides):
        return None
    return Deck(course, files.pop(), slides)


def insert_html(ov):
    """插页的样子：模板的页眉 + 标题 + 学伴写的受限 HTML（不带属性，按白名单检查过）。"""
    body = next(b["html"] for b in ov["blocks"] if b["type"] == "html")
    return ('<div class="tag"><span class="num">+</span><span class="txt">学伴补充 · 为你加的一页</span><div class="rule"></div></div>'
            f'<div class="body-wrap wb-ins"><h1 class="tight">{html.escape(ov["title"])}</h1><div class="wb-ins-body">{body}</div></div>')


FRAME_CSS = """<style>
/* 幻灯片固定 1280×720 再整体缩放；放映框比 1280 窄时别让它先被挤窄，否则两边的内容会被切掉 */
#stage{flex:none}
.wb-ins-body{font-size:20px;line-height:1.75;color:var(--ink-2,#41556F);max-width:46em}
.wb-ins-body p{margin-bottom:12px}.wb-ins-body ul,.wb-ins-body ol{margin:0 0 12px 1.4em}
.wb-ins-body li{margin-bottom:6px}.wb-ins-body strong{color:var(--ink,#152438)}
.wb-ins-body code{font-family:var(--math,monospace);background:#EEF2F8;padding:1px 6px}
.slide.wb-ins-slide::after{content:"学伴补充";position:absolute;top:22px;right:28px;font-size:13px;
  color:#fff;background:#1B5FD1;padding:3px 10px;border-radius:12px}
#hlp{display:none}
</style>"""

AFTER = """<script>/* 工作台：翻页时告诉外层放映页当前这张是哪一页 */
(function(){if(typeof show!=='function')return;var _s=show;
show=function(i){_s(i);try{var s=S[cur]||{},el=document.querySelector('#stage .slide');
if(el&&s.wb&&s.wb.overlay)el.classList.add('wb-ins-slide');
if(window.parent!==window)window.parent.postMessage({type:'wb-slide',at:cur,total:S.length,wb:s.wb||{}},location.origin);}catch(e){}};
window.wbGo=function(d){show(cur+d)};window.wbTo=function(i){show(i)};window.wbAt=function(){return cur};
addEventListener('message',function(e){if(e.origin!==location.origin)return;var d=e.data||{};
if(d.type==='wb-go')show(cur+d.step);else if(d.type==='wb-to')show(d.at);});
show(typeof cur==='number'?cur:0);})();
</script>"""


def frame(deck, inserts):
    """送给放映页的 deck：播放器启动前标页、插入学伴插页；末尾加翻页通知。inserts：[(锚点页, 补充)]。"""
    src = deck.source
    pages = [deck.pages.get(n) for n in range(1, len(deck.texts) + 1)]
    ins = sorted(((deck.slides[pid], ov["id"], pid, insert_html(ov), ov["kp_id"]) for pid, ov in inserts if pid in deck.slides),
                 key=lambda x: (-x[0], x[1]))
    data = json.dumps({"pages": pages, "ins": [{"after": a, "id": i, "page": p, "h": h, "kp": k} for a, i, p, h, k in ins]},
                      ensure_ascii=False).replace("</", "<\\/")
    before = ("<script>/* 工作台：标页、插入学伴插页 */\n(function(){var D=" + data + ";\n"
              "for(var i=0;i<S.length;i++)S[i].wb={page:D.pages[i]||null,slide:i+1};\n"
              "D.ins.forEach(function(x){var at=x.after;var base=S[at-1]||{p:-1};"
              "S.splice(at,0,{p:base.p,h:x.h,wb:{page:x.page,overlay:x.id,kp:x.kp}});});})();\n</script>\n")
    m = ENGINE.search(src)
    if not m:
        raise ValueError("deck 里找不到播放器脚本（s-push-v1 要有 function show）")
    head = src.lower().find("</head>")
    out = src[:m.start()] + before + src[m.start():]
    if head >= 0:
        out = out[:head] + FRAME_CSS + out[head:]
    return out + AFTER
