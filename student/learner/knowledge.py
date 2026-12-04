"""本机课程包里的知识点。"""
import hashlib
import json
import pathlib

import yaml


def load_knowledge(course_dir):
    """{知识点 ID: 条目}，取自 knowledge_points.yaml。"""
    path = pathlib.Path(course_dir) / "course/knowledge/knowledge_points.yaml"
    return {k["id"]: k for k in yaml.safe_load(path.read_text(encoding="utf8"))["knowledge_points"]}


def kp_rev(kp):
    """知识点内容指纹，算法见 overlay-rules.yaml 的 fingerprints.kp_rev。"""
    body = {k: v for k, v in kp.items() if k not in ("session", "pages")}
    text = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf8")).hexdigest()[:16]
