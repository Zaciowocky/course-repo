"""上报的草稿与发件箱。任务书 2.2“report_id 去重、离线排队补报；发送前给学生中文预览”，4.4“当天 22:00 补报离线期间未发出的报告”。

- 预览时生成草稿 <data>/_reports/drafts/<课节>.json，report_id 当时就定；学生确认时按 report_id 把这份草稿原样移进发件箱：看到的就是发出去的
- 发件箱 outbox/<report_id>.json，按确认先后发。发出去了、或课程服务说收过（DATA-409-01）→ sent/；
  课程服务拒收（格式、课程、版本不对，再发也一样）→ rejected/ 并记原因，不再重发
- 连不上、服务出错、没登录、登录过期、没改密、撤回了授权：留在发件箱。打开工作台时、每天 22:00、学生点“现在补报”时再发
- 发之前先问课程服务要哪版上报格式，对不上就先不发
"""
import json
import logging
import pathlib
import re
import threading
from datetime import datetime, timedelta, timezone

import report as rp
from hub import HubError
from learner.store import LocalError
from review import save_json

FORMAT = rp.SCHEMA["properties"]["schema_version"]["const"]
REPORT_ID = rp.SCHEMA["properties"]["report_id"]["pattern"]
SEND_AT = 22                                          # 每天几点补报
log = logging.getLogger("workbench.outbox")


def seconds_until(now, hour=SEND_AT):
    """本机时间 now 到下一个 hour 点整还有几秒。"""
    at = now.replace(hour=hour, minute=0, second=0, microsecond=0)
    return ((at if at > now else at + timedelta(days=1)) - now).total_seconds()


def keep_sending(outbox, stop, clock=lambda: datetime.now().astimezone()):
    """开工作台时补报一次，之后每天 22:00 再补报；stop 置位就停。"""
    while True:
        try:
            outbox.flush()
        except Exception:                             # 补报出了意外也不能让这个线程死掉
            log.exception("补报失败")
        if stop.wait(seconds_until(clock())):
            return


class Outbox:
    def __init__(self, data_dir, store, account, learner, now=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")):
        """learner：取 learner.db 的函数（看授权）；account 为 None = 没配置课程服务，只排队不发。"""
        self.root, self.store, self.account, self.learner, self.now = pathlib.Path(data_dir) / "_reports", store, account, learner, now
        self._lock, self.last = threading.Lock(), None

    def _list(self, box):
        items = []
        for p in (self.root / box).glob("*.json"):
            try:
                items.append(json.loads(p.read_text(encoding="utf8")))
            except (FileNotFoundError, ValueError):   # 正好被移走了，或手改坏了：这次先不管
                log.warning("读不了 %s", p.name)
        return sorted(items, key=lambda i: (i["confirmed_at"], i["report"]["report_id"]))

    def draft(self, learner, course, session_id):
        tier = learner.get_report_tier()["tier"]
        if tier is None:
            raise LocalError("LOCAL-409-02", "还没选上报档位：选了标准或最少才会上报")
        try:
            report = rp.build(learner, course, self.store.course_dir, session_id, tier, self.store.tally.get(course, session_id))
        except LookupError as e:
            raise LocalError("LOCAL-404-01", str(e)) from e
        save_json(self.root / "drafts" / f"{session_id}.json", report)
        return {"tier": tier, **rp.preview(report, course)}

    def confirm(self, learner, course, session_id, report_id):
        path = self.root / "drafts" / f"{session_id}.json"
        draft = json.loads(path.read_text(encoding="utf8")) if re.fullmatch(r"S\d{2}", session_id) and path.exists() else None
        if not draft or draft["report_id"] != report_id or draft["tier"] != learner.get_report_tier()["tier"]:
            raise LocalError("LOCAL-409-03", "预览已经变了（或档位改了），请重新看一遍再确认")
        save_json(self.root / "outbox" / f"{report_id}.json", {"report": draft, "confirmed_at": self.now(), "tries": 0, "error": None})
        path.unlink()
        return self.flush()

    def withdraw(self, report_id):
        """确认了但还没发出去的，学生可以撤回。"""
        with self._lock:
            path = self.root / "outbox" / f"{report_id}.json"
            if not re.fullmatch(REPORT_ID, report_id) or not path.exists():
                return False
            path.unlink()
            return True

    def flush(self):
        """把发件箱里的按确认先后发出去；遇到连不上、要登录这类问题就停，留着下次再发。"""
        with self._lock:
            pending, result = self._list("outbox"), {"at": self.now(), "sent": 0, "rejected": 0, "error": None}
            try:
                if pending:
                    token = self._ready(pending[0]["report"]["course_id"])
                    for item in pending:
                        result[self._send(token, item)] += 1
            except (LocalError, HubError) as e:
                result["error"] = {"code": e.code, "message": e.message}
            self.last = result
        return self.state()

    def _ready(self, course_id):
        if self.account is None:
            raise LocalError("LOCAL-412-02", "还没配置课程服务地址（启动时加 --hub），报告先存着")
        if self.learner().get_report_tier()["tier"] is None:
            raise LocalError("LOCAL-409-02", "已撤回上报授权，待发的报告不发；要发请重新选档位")
        token = self.account.token()
        wanted = self.account.hub.course_version(token, course_id).get("report_schema_version")
        if wanted != FORMAT:
            raise LocalError("LOCAL-409-04", f"课程服务要的上报格式是 {wanted}，工作台用的是 {FORMAT}，先不发")
        return token

    def _send(self, token, item):
        path, report = self.root / "outbox" / f"{item['report']['report_id']}.json", item["report"]
        try:
            out = self.account.hub.report_progress(token, report)
        except HubError as e:
            if e.status == 422 and e.code.startswith("DATA-422"):          # 格式不对：再发也一样
                return self._move(path, item, "rejected", f"{e.code} {e.message}")
            save_json(path, {**item, "tries": item["tries"] + 1, "error": f"{e.code} {e.message}"})
            raise
        errors = out.get("errors") or []
        if out.get("accepted") == 1 or errors[:1] and errors[0].startswith("DATA-409-01"):
            return self._move(path, item, "sent", errors[0] if errors else None)
        return self._move(path, item, "rejected", "；".join(errors) or "课程服务没收")

    def _move(self, path, item, box, note):
        save_json(self.root / box / path.name, {**item, "tries": item["tries"] + 1, "error": None, "done_at": self.now(), "note": note})
        path.unlink()
        return box

    def state(self):
        def brief(item):
            r = item["report"]
            return {"report_id": r["report_id"], "session_id": r["session_id"], "tier": r["tier"], "period": r["period"],
                    **{k: item.get(k) for k in ("confirmed_at", "tries", "error", "done_at", "note")}}
        return {"pending": [brief(i) for i in self._list("outbox")], "sent": [brief(i) for i in self._list("sent")][-20:],
                "rejected": [brief(i) for i in self._list("rejected")], "last": self.last, "send_at": f"每天 {SEND_AT}:00"}
