"""课程改版后对照迁移清单：本机已有的补充定去留（挂回 / 复核 / 停用），画像里受影响的知识点标待复核。任务书 2.2、4.1、4.5。

规则见 contracts/overlay-rules.yaml 的 rebind 一节、profile-rules.yaml 的 pending_when.kp_changed；清单格式见 migrations.schema.json。
- 清单在课程包 materials/migrations/<to>.yaml；不合格的当作没有，原因记进结果
- 补充：先算好每份怎么处理，再把 _overlay/<课程>/ 整个备份到 _rebind/<课程>.backup/ 后逐份改；中途出错就还原，
  学生看到的要么全是改版前的、要么全是改版后的。上次没做完（断电）留下的备份，先还原再重做
- 画像：一个事务里改完。补充和画像各自记着对照到哪个版本，哪边没做完，下次启动接着做
- 每次的结果追加到 <data>/_rebind/<课程>.jsonl：只有 ID、版本和结论，没有补充内容
- 版本号带不带 v 都当同一个（补充、学习事件里两种写法都有）
"""
import json
import logging
import os
import pathlib
import shutil
import tempfile
from datetime import datetime, timezone

import jsonschema

import check_overlay as co

SCHEMA = json.loads((co.ROOT / "contracts/migrations.schema.json").read_text(encoding="utf8"))
STRICT = ("disable", "review", "keep")                 # 一份补充被几条变更命中时取最严的
STATUS = co.RULES["rebind_status"]
BLOCKS = {d["properties"]["type"]["const"] for name, d in co.SCHEMA["definitions"].items() if name.endswith("_block")}
log = logging.getLogger("workbench.rebind")


def plain(version):
    return version[1:] if isinstance(version, str) and version.startswith("v") else version


def load_lists(course_dir, course_id):
    """课程包里的迁移清单。返回 ({from: 清单}, {文件名: 不合格的原因})。"""
    lists, bad = {}, {}
    for path in sorted((pathlib.Path(course_dir) / "materials/migrations").glob("*.yaml")):
        try:
            doc = co._yaml(path)
            problems = [e.message for e in jsonschema.Draft7Validator(SCHEMA).iter_errors(doc)][:3]
        except Exception as e:                          # YAML 写坏了
            doc, problems = None, [f"读不出来：{type(e).__name__}"]
        if not problems:
            problems = [msg for ok, msg in ((doc["course_id"] == course_id, "course_id 不是这门课"),
                                           (path.stem == doc["to"], "文件名与 to 不一致"),
                                           (doc["from"] not in lists, f"从 {doc['from']} 出发的清单不止一份")) if not ok]
        if problems:
            bad[path.name] = problems
        else:
            lists[doc["from"]] = doc
    return lists, bad


def chain(lists, start, end):
    """从 start 一份份接到 end。返回 (接上的清单, 是否一份不缺)；缺一份就停在那里，已接上的照样用。"""
    hops, version = [], plain(start)
    while version != plain(end):
        doc = lists.get(version)
        if doc is None or doc in hops:
            return hops, False
        hops.append(doc)
        version = doc["to"]
    return hops, True


def hits(hops, item):
    """清单里命中 item 的变更（item 是补充，或画像的一行：只有 kp_id）。返回 (最严的处理, 命中的变更类型, 挪完节点后的 page_id)。"""
    page, node, actions, types = item.get("page_id"), item.get("node_id"), [], []
    for doc in hops:
        for ch in doc["changes"]:
            to = next((m["to_page"] for m in ch.get("moves", []) if m["node"] == node), None)
            if to or page in ch.get("pages", []) or node in ch.get("nodes", []) or item["kp_id"] in ch.get("kps", []):
                actions.append(ch["overlay_action"])
                types.append(ch["type"])
            page = to or page
    return next((a for a in STRICT if a in actions), None), list(dict.fromkeys(types)), page


def decide(ov, course, lists):
    """一份补充的去留。返回 (结论 keep / review / disable, 改好的补充, 说明)。"""
    hops, complete = chain(lists, ov["course_version"], course.version)
    action, types, page = hits(hops, ov)
    moved = {**ov, "page_id": page}
    result = co.rebind(moved, course, action, complete)
    if result == "disable" and action != "disable":
        why = "页面、节点或知识点不在了，或知识点已停用"
    elif action in ("disable", "review") or (action == "keep" and complete):
        why = f"清单（{'、'.join(types)}）：{action}"
    else:
        why = ("清单没写到" if complete else "清单缺了，接不到当前版本") + ("，内容没变" if result == "keep" else "，内容变了")
    if result == "disable":
        moved = dict(ov)                                # 停用的留在原处
    elif result == "keep":
        moved.update(course_version=course.version, kp_rev=co.kp_rev(course.kps[ov["kp_id"]]),
                     node_rev=course.node(page, ov["node_id"])["rev"])
        problems = co.check({**moved, "blocks": [b for b in moved["blocks"] if b.get("type") in BLOCKS]}, course)
        if problems:
            result, why, moved = "review", f"挂回后检查不过（{problems[0]}）", {**ov, "page_id": page}
    if ov["status"] == "needs_review" and result == "keep":
        result, why = "review", "已在待复核，等学伴按新内容重写"
    moved["status"] = STATUS[result]
    return result, moved, why


def _write(path, ov):
    """先写临时文件再改名，断电不会留半份。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf8", newline="\n") as f:
        json.dump(ov, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def _restore(root, backup):
    shutil.rmtree(root, ignore_errors=True)
    backup.rename(root)


def _recover(root, backup):
    """上次没做完：备份还没做好（原目录没动过）就丢掉备份；改到一半就还原。"""
    shutil.rmtree(backup.with_name(backup.name + ".tmp"), ignore_errors=True)
    if backup.exists():
        log.warning("上次再绑定没做完，先还原到改版前")
        _restore(root, backup)


def _overlays(store, course, lists, work):
    root, backup = store.root / course.id, work / f"{course.id}.backup"
    _recover(root, backup)
    plans, skipped, taken = [], [], {}
    for path in sorted(root.glob("PG-*/*.json")) if root.exists() else []:
        try:
            ov = json.loads(path.read_text(encoding="utf8"))
            if ov["status"] == "disabled" or plain(ov["course_version"]) == plain(course.version):
                continue
            result, new, why = decide(ov, course, lists)
            if new["page_id"] != ov["page_id"]:         # 跟着节点挪页：编号在新页被占了就顺延
                prefix, used = ov["id"][:-2], taken.setdefault(new["page_id"], set())
                used = used | {p.stem for p in (root / new["page_id"]).glob(f"{prefix}[0-9][0-9].json")}
                new["id"] = next(i for i in [ov["id"], *(f"{prefix}{n:02d}" for n in range(1, 100))] if i not in used)
                taken[new["page_id"]].add(new["id"])
        except Exception as e:                          # 手改坏的、编号用完的：不动它，展示时照样被检查挡住
            skipped.append({"file": path.relative_to(root).as_posix(), "why": type(e).__name__})
            continue
        if new != ov:                                   # 待复核的再遇到改版、结论没变：不用动
            plans.append((path, ov, new, result, why))
    if not plans:
        return {"overlays": [], "skipped": skipped}
    work.mkdir(parents=True, exist_ok=True)
    tmp = backup.with_name(backup.name + ".tmp")
    shutil.copytree(root, tmp)
    tmp.rename(backup)                                  # 备份做完才改名，半份备份不会被当成能还原的
    try:
        for path, ov, new, _, _ in plans:
            target = root / new["page_id"] / f"{new['id']}.json"
            _write(target, new)
            if target != path:
                path.unlink()
    except Exception as e:
        _restore(root, backup)
        log.warning("再绑定中途出错（%s），已还原到改版前，下次启动再试", e)
        return {"overlays": [], "skipped": skipped, "failed": f"{type(e).__name__}，已还原到改版前"}
    shutil.rmtree(backup)
    return {"skipped": skipped, "overlays": [
        {"id": ov["id"], "page_id": ov["page_id"], "from_version": ov["course_version"], "result": result, "why": why,
         **({"moved_to": f"{new['page_id']}/{new['id']}"} if (new["page_id"], new["id"]) != (ov["page_id"], ov["id"]) else {})}
        for _, ov, new, result, why in plans]}


def _profile(learner, course, lists):
    checked, changed = [], []
    for kp_id, (version, rev) in learner.kp_versions().items():
        if plain(version) == plain(course.version):
            continue
        checked.append(kp_id)
        kp = course.kps.get(kp_id)
        if not kp or kp.get("retired"):
            continue
        hops, complete = chain(lists, version, course.version)
        action = hits(hops, {"kp_id": kp_id})[0]
        if action in ("review", "disable") or (not (action == "keep" and complete) and rev != co.kp_rev(kp)):
            changed.append(kp_id)
    if checked:
        learner.mark_kp_changed(course.version, checked, changed)
    return {"kps_checked": len(checked), "kps_changed": changed}


def run(store, open_learner=None):
    """工作台启动时调用。open_learner 打开 learner.db（没有这个文件就不处理画像）。返回这次的结果；什么都没动返回 None。"""
    course, data_dir = store.course(), store.root.parent
    work = data_dir / "_rebind"
    lists, bad = load_lists(store.course_dir, course.id)
    out = {"at": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
           "course_id": course.id, "version": course.version, "bad_lists": bad, **_overlays(store, course, lists, work)}
    out.update(kps_checked=0, kps_changed=[])
    if open_learner and (data_dir / "learner.db").exists():
        try:
            out.update(_profile(open_learner(), course, lists))
        except Exception as e:
            log.warning("画像没对照完（%s），下次启动再试", e)
            out["profile_failed"] = type(e).__name__
    if not (out["overlays"] or out["kps_checked"] or out.get("failed") or out.get("profile_failed")):
        return None
    work.mkdir(parents=True, exist_ok=True)
    with open(work / f"{course.id}.jsonl", "a", encoding="utf8", newline="\n") as f:
        f.write(json.dumps(out, ensure_ascii=False) + "\n")
    return out
