"""进度上报（report.v0.2）：从 learner.db 算出一节课的统计数字，按档位裁剪，再生成给学生看的中文预览。任务书 2.2、4.4。

- 只出统计数字：不带聊天、提问、题目与答案原文，不带错题本条目、讲解偏好、自述基础、误区证据、遗忘参数、精确掌握概率、
  逐条事件与精确时间（契约 report.schema.json 也从结构上挡住）
- 知识点的数字是累计的（这门课这个版本从头到现在）：服务端每人每知识点只取最新一条，最新一条就是学生现在的样子
- 生成后先按契约校验一遍，不合格就不给预览、不发
- 补充生成了几份、降级为提示几次，按课节记在本机 <data>/_reports/overlay_tally.json，重启不丢
"""
import json
import pathlib
import re
import threading
import uuid
from datetime import datetime, timezone

import jsonschema
from learner.store import LocalError

import deck as dk

REPO = pathlib.Path(__file__).resolve().parents[2]
SCHEMA = json.loads((REPO / "contracts/report.schema.json").read_text(encoding="utf8"))
VALIDATOR = jsonschema.Draft7Validator(SCHEMA)
WORKBENCH_VERSION = "0.4.0"
TIERS = ("standard", "minimal")
STAY_CAP, DAY = 600, 86400                     # 每次页面停留先截到 600 秒，累计上限一天（契约 duration_s）
BANDS = ((0.95, "high"), (0.6, "mid"), (0.0, "low"))
COUNTS = ("generated", "degraded_to_hint")
STATE_TEXT = {"unseen": "还没学", "gap": "有缺口", "partial": "初步掌握", "transfer": "能迁移"}
BAND_TEXT = {"low": "低", "mid": "中", "high": "高"}
BRANCH_TEXT = {"direct": "直接进核心", "remedial": "插了短补习", "diagnostic": "先做了区分性诊断", "skipped": "跳过了"}
WITHHELD = ("聊天和提问的原文、题目和答案的原文、错题本、讲解偏好、自述基础、误区的具体证据、遗忘参数、"
            "精确的掌握概率、逐条的学习记录和精确时间")


class Tally:
    """补充按课节计数：生成了几份、降级为提示几次。页面不认识时记在“-”下，只算进总数。"""

    def __init__(self, data_dir):
        self.path = pathlib.Path(data_dir) / "_reports" / "overlay_tally.json"
        self._lock = threading.Lock()

    def read(self):
        try:
            return json.loads(self.path.read_text(encoding="utf8"))
        except (FileNotFoundError, ValueError):            # 还没有，或手改坏了：从零记
            return {}

    def add(self, course, page_id, key):
        session = page_id.split("-")[1] if page_id in course.pages else "-"
        with self._lock:
            data = self.read()
            counts = data.setdefault(course.id, {}).setdefault(course.version, {}).setdefault(session, dict.fromkeys(COUNTS, 0))
            counts[key] += 1
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            with open(tmp, "w", encoding="utf8", newline="\n") as f:
                json.dump(data, f, ensure_ascii=False, indent=1)
            tmp.replace(self.path)

    def get(self, course, session_id):
        return {**dict.fromkeys(COUNTS, 0), **self.read().get(course.id, {}).get(course.version, {}).get(session_id, {})}

    def total(self, key):
        return sum(s.get(key, 0) for versions in self.read().values() for sessions in versions.values() for s in sessions.values())


def tag(version):
    """课程版本写成 tag 的样子：0.2.0 → v0.2.0。"""
    return version if version.startswith("v") else f"v{version}"


def band(p):
    """掌握概率 → 区间（不上报精确值）。分界与任务书 4.3 的四档阈值一致。"""
    return None if p is None else next(name for floor, name in BANDS if p >= floor)


def day(learner, ts):
    """库里的 UTC 时间 → 学生本机的日期。"""
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc).astimezone(learner.tz).date().isoformat()


def _pages_done(course_dir, pages, lesson, entered):
    """进过、且页上的即学即测都做对了的页数；没有即学即测的页进过就算。"""
    status = lesson["activity_status"]
    acts = lambda p: set(re.findall(r"ACT-S\d{2}-\d{3}", (course_dir / p["file"]).read_text(encoding="utf8")))   # noqa: E731
    return sum(p["id"] in entered and all(status.get(a) == "done" for a in acts(p)) for p in pages)


def build(learner, course, course_dir, session_id, tier, counts):
    """session_id 这一节的报告（已带 report_id、已按契约校验）。counts：这一节补充的 {generated, degraded_to_hint}。"""
    pages = [p for p in course.pages.values() if p["id"].split("-")[1] == session_id]
    if not pages:
        raise LookupError("没有这一节")
    if tier not in TIERS:
        raise LocalError("LOCAL-422-01", "档位只能是 standard（标准）或 minimal（最少）")
    lesson = learner.get_lesson_state(course_id=course.id, session_id=session_id)["lesson"]
    if lesson is None:
        raise LocalError("LOCAL-404-01", f"{session_id} 还没开始学，没有可上报的")
    nums = learner.report_numbers(course.id, course.version, session_id, list(dict.fromkeys(
        kp for p in pages for kp in (p.get("kps") or [p["kp"]]))), STAY_CAP)
    states = {s["kp_id"]: s for s in learner.get_kp_state(kp_ids=list(nums["kps"]))["items"]}
    stats = []
    for kp_id, n in nums["kps"].items():
        s, row = states[kp_id], {"kp_id": kp_id, "state": states[kp_id]["state"]}
        if tier == "standard":
            row.update({"mastery_band": band(s["p_mastery"]), "hint_level_max": n["hint_level_max"]})
            row.update({k: s[k] for k in ("attempts", "correct_alone", "correct_with_hint", "wrong", "transfer_attempts", "transfer_correct")})
            row.update(misconceptions=[{"code": m["code"], "count": m["count"]} for m in s["misconceptions_active"]], questions=s["ask_count"],
                       questions_open=n["questions_open"], reviews_due=n["reviews_due"], reviews_done=n["reviews_done"],
                       duration_s=min(n["duration_s"], DAY))
            row = {k: v for k, v in row.items() if v is not None}       # 还没作答就没有提示级别、没有掌握区间
        stats.append(row)
    today = day(learner, learner.now())
    first = min([lesson["started_at"], *(n["first_ts"] for n in nums["kps"].values() if n["first_ts"])])
    progress = {"pages_total": len(pages), "pages_done": _pages_done(pathlib.Path(course_dir), pages, lesson, set(nums["pages_entered"])),
                "study_seconds": min(nums["study_seconds"], DAY)}
    if lesson["warmup_branch"]:
        progress["warmup_branch"] = lesson["warmup_branch"]
    report = {"schema_version": "report.v0.2", "contract_version": SCHEMA["version"], "workbench_version": WORKBENCH_VERSION,
              "report_id": str(uuid.uuid4()), "course_id": course.id, "course_version": tag(course.version), "session_id": session_id,
              "tier": tier, "period": {"from": min(day(learner, first), today), "to": today}, "progress": progress, "kp_stats": stats}
    if tier == "standard":
        report["overlay_stats"] = {k: counts[k] for k in COUNTS}
    if getattr(course, "mode", "normal") == "reading":
        deck = dk.find(course) is not None                # 放映模式：题包作答是正式证据，只报做过题的知识点
        report["kp_stats"] = [s for s in report["kp_stats"] if deck and states[s["kp_id"]].get("attempts")]
        pages_seen = []
        for p in learner.reading_stats(course.id, course.version, session_id, deck=deck):
            page = course.pages.get(p["page_id"])
            if page:
                pages_seen.append({**p, "kp_id": page["kp"]})
        report["reading"] = {"pages": pages_seen}
    error = next(VALIDATOR.iter_errors(report), None)
    if error:
        raise LocalError("LOCAL-422-01", f"报告不合契约（{'/'.join(map(str, error.path)) or '整体'}：{error.message}），没生成")
    return report


def _minutes(seconds):
    return "不到 1 分钟" if seconds < 60 else f"约 {round(seconds / 60)} 分钟"


def preview(report, course):
    """给学生看的中文预览：会发出去的每一项，和不会发出去的。"""
    p, standard = report["progress"], report["tier"] == "standard"
    period = report["period"]["from"] + ("" if report["period"]["from"] == report["period"]["to"] else f" 至 {report['period']['to']}")
    lines = [f"课程 {report['course_id']} {report['course_version']} · 课节 {report['session_id']} · {period} · "
             + ("标准档：进度和每个知识点的统计数字" if standard else "最少档：只有进度和每个知识点在哪一档"),
             f"课节进度：{p['pages_total']} 页里完成 {p['pages_done']} 页；"
             + (f"课前 warm-up {BRANCH_TEXT[p['warmup_branch']]}；" if "warmup_branch" in p else "")
             + f"学习{_minutes(p['study_seconds'])}"]
    kps = []
    for s in report["kp_stats"]:
        kp = course.kps.get(s["kp_id"], {})
        parts = [STATE_TEXT[s["state"]]]
        if standard:
            names = {m["code"]: m["name"] for m in kp.get("misconceptions", [])}
            parts += [f"掌握程度{BAND_TEXT[s['mastery_band']]}" if "mastery_band" in s else "还没有掌握程度",
                      f"作答 {s['attempts']} 次（独立做对 {s['correct_alone']}、提示后做对 {s['correct_with_hint']}、做错 {s['wrong']}）"
                      + (f"，最高用到第 {s['hint_level_max']} 级提示" if "hint_level_max" in s else ""),
                      f"迁移题做对 {s['transfer_correct']}/{s['transfer_attempts']}",
                      *(f"误区「{names.get(m['code'], '其他')}」{m['count']} 次" for m in s["misconceptions"]),
                      f"提问 {s['questions']} 次（没解决 {s['questions_open']}）",
                      f"复习到期 {s['reviews_due']}、做过 {s['reviews_done']}", f"用时{_minutes(s['duration_s'])}"]
        kps.append({"kp_id": s["kp_id"], "title": kp.get("title", ""), "text": "；".join(parts)})
    if standard:
        o = report["overlay_stats"]
        lines.append(f"个性化补充：生成 {o['generated']} 份，降级为提示 {o['degraded_to_hint']} 次")
    if "reading" in report:
        reads = report["reading"]["pages"]
        lines.append(f"阅读页展开：{len(reads)} 页有记录，共展开补充 {sum(p['reveals'] for p in reads)} 次")
        if any("pack_answers" in p for p in reads):
            lines.append(f"放映：点“这页不懂” {sum(p['reveals'] for p in reads)} 次，做题包 {sum(p['pack_answers'] for p in reads)} 道"
                         f"（答对 {sum(p['pack_correct'] for p in reads)}），向学伴提问 {sum(p['asks'] for p in reads)} 次，"
                         f"看学伴插页 {sum(p.get('inserted_views', 0) for p in reads)} 次")
    return {"report_id": report["report_id"], "lines": lines, "kps": kps, "withheld": f"不会发出去：{WITHHELD}"}
