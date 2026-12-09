"""实验二、三跑进 CI（人数改小）：只查跑得通、和规则本身一定成立的关系，比例的大小写在报告里，不在这里卡。"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import profile_trials as pt  # noqa: E402


def test_judgement_follows_profile_rules():
    rows = pt.judgement(per_cell=20)
    assert len(rows) == len(pt.CONDITIONS) * len(pt.TRUTHS) * 20 * pt.MAX_N
    for r in rows:
        decided = r["n"] >= pt.RULES["states"]["min_evidence"]
        assert (r["ours"] is not None) == decided and (r["no_other"] is not None) == decided    # 不到 3 题待确认
        if r["ours"]:
            assert r["no_other"] and r["p_only"]               # 现在的规则判会，去掉误区那条也一定判会
        assert r["truth"] != "会" or r["knows"]                # 起点就会的一直会
    report = "\n".join(pt.judgement_report(rows))
    assert all(label in report for label in pt.METHODS)


def test_routing_layers_nest():
    rows = pt.routing(per_cell=8)
    assert {r["condition"] for r in rows} == {"没学过 S01", "学过 S01"} and len(rows) == 2 * 8 * len(pt.PRE)
    for r in rows:
        assert not r["profile_only"] or r["ours"]              # 画像已确认有缺口的一定补
        assert not r["ours"] or r["one_layer"]                 # 两层补的，一层也一定补（第二层只会少补）
        assert r["probed"] == (r["layer1"] != "")
    report = "\n".join(pt.routing_report(rows))
    assert "两层（现在的做法）" in report and "不考，只看画像" in report
