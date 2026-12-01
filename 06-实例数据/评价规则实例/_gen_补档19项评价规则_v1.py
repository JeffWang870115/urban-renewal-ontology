# -*- coding: utf-8 -*-
"""
补档19项评价规则生成器 v1（2026-11-30，第二步：19 项无档位指标补档）
======================================================================
背景：55 项指标中 36 项已有评价档位（见统合版三份源），余 19 项无档位。
手册《评价标准建议》附件一逐项核对：19 项里仅 29/47 有数值档位；
20/21/24/25/26/55 为 R-N 定性型（大王 2026-11-19 已批不做数值分档）；
其余 11 项手册未给数值标准，由大王 2026-11-30 定四档，标「模拟评价等级」。

本生成器产出第四份源 TTL（城市体检实例-补档评价规则.ttl），
由 _gen_评价规则统合版_v1.py 并入统合版；不改已有三份源。

三类口径（写入 sourceScope / basedOn，禁止冒充标准原文）：
  manual   = 手册原文四档（29/47），basedOn Policy_评价标准建议2026
  na       = 定性型·不适用（20/21/24/25/26/55），evaluationOutput=EvaluationOutput_不适用，不建 RatingBand
  simulated= 模拟评价等级·大王 2026-11-30 定档（11 项），basedOn Policy_大王定档20261130

档位区间统一半开 [lo, hi)：含下界不含上界；逆向指标（越小越好）用上闭下开 (lo, hi]，
避免边界值双命中（34/35/42 旧 bug 不在此批，另案挂账）。

纪律：Path(__file__)；断言前置写盘；CRLF=0；指标名从 yaml 动态取；引用编号带出处。
"""
from __future__ import annotations

import yaml
from pathlib import Path
from rdflib import Graph, Literal, Namespace, RDF, RDFS

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[1]
YAML = PROJ / "04-指标映射/55项指标.yaml"
OUT = HERE / "城市体检实例-补档评价规则.ttl"

UR = Namespace("https://ontology.cset-digital.cn/urban-renewal#")
RDFS_NS = Namespace("http://www.w3.org/2000/01/rdf-schema#")

FOUR_TIER = {"很好", "较好", "一般", "不足"}
THREE_TIER = {"未配建", "配建不达标", "达标"}

# (序号, 类别, direction, 量纲, 四档[(label, lo, hi, 含lo, 含hi)] 或 None, 大王表述备注)
# 档位值全部来自大王 2026-11-30 指令原文；半开区间编码见文件头。
ROWS = [
    (29, "manual", "正向", "㎡/人",
     [("很好", 0.2, None, True, False), ("较好", 0.15, 0.2, True, False),
      ("一般", 0.1, 0.15, True, False), ("不足", None, 0.1, False, False)], None),
    (47, "manual", "正向", "%",
     [("很好", 100, None, True, False), ("较好", 80, 100, True, False),
      ("一般", 60, 80, True, False), ("不足", None, 60, False, False)], None),

    (20, "na", None, "个", None, None),
    (21, "na", None, "个", None, None),
    (24, "na", None, "个", None, None),
    (25, "na", None, "个", None, None),
    (26, "na", None, "个", None, None),
    (55, "na", None, "个", None, None),

    (40, "simulated", "正向", "%",
     [("很好", 80, None, True, False), ("较好", 60, 80, True, False),
      ("一般", 40, 60, True, False), ("不足", None, 40, False, False)], None),
    (41, "simulated", "正向", "%",
     [("很好", 90, None, True, False), ("较好", 75, 90, True, False),
      ("一般", 60, 75, True, False), ("不足", None, 60, False, False)], None),
    (43, "simulated", "正向", "m³/h/km²",
     [("很好", 150, None, True, False), ("较好", 120, 150, True, False),
      ("一般", 100, 120, True, False), ("不足", None, 100, False, False)], None),
    (50, "simulated", "正向", "%",
     [("很好", 100, None, True, False), ("较好", 85, 100, True, False),
      ("一般", 70, 85, True, False), ("不足", None, 70, False, False)], None),
    (45, "simulated", "正向", "个/万人",
     [("很好", 0.5, None, True, False), ("较好", 0.3, 0.5, True, False),
      ("一般", 0.1, 0.3, True, False), ("不足", None, 0.1, False, False)],
     "大王2026-11-30批注确认：指标结果是数量（个），评价时按「个/万人」换算输出评价等级；分母概念=建成区常住人口（主TTL ur:PermanentPopulation），值=640500 在 ABox UD_01.residentPopulation 维护（2025统计公报64.05万，大王12-01统一口径）；yaml 名为数量（个）"),
    (46, "simulated", "逆向", "座/万人",
     [("很好", None, 0, False, True), ("较好", 0, 0.05, False, True),
      ("一般", 0.05, 0.1, False, True), ("不足", 0.1, None, False, False)],
     "大王2026-11-30批注确认：指标结果是数量（座），评价时按「座/万人」换算输出评价等级；分母概念=建成区常住人口（主TTL ur:PermanentPopulation），值=640500 在 ABox UD_01.residentPopulation 维护（2025统计公报64.05万，大王12-01统一口径）；yaml 名为数量（座）"),
    (19, "simulated", "正向", "%",
     [("很好", 85, None, True, False), ("较好", 70, 85, True, False),
      ("一般", 60, 70, True, False), ("不足", None, 60, False, False)], None),
    (22, "simulated", "正向", "%",
     [("很好", 90, None, True, False), ("较好", 85, 90, True, False),
      ("一般", 75, 85, True, False), ("不足", None, 75, False, False)], None),
    (23, "simulated", "逆向", "条",
     [("很好", None, 1, False, False), ("较好", 1, 4, True, False),
      ("一般", 4, 11, True, False), ("不足", 11, None, True, False)],
     "大王档位：0条 / 1~3条 / 4~10条 / >10条；整数计数用半开区间 [1,4)=1~3、[4,11)=4~10、≥11=>10"),
    (36, "simulated", "正向", "个",
     [("很好", 5, None, True, False), ("较好", 3, 5, True, False),
      ("一般", 1, 3, True, False), ("不足", None, 1, False, False)],
     "大王档位：≥5 / 3~4 / 1~2 / 0个或负增长；整数计数 [3,5)=3~4、[1,3)=1~2、<1=0或负"),
    (54, "simulated", "正向", "%",
     [("很好", 100, None, True, False), ("较好", 90, 100, True, False),
      ("一般", 80, 90, True, False), ("不足", None, 80, False, False)], None),
]

BASIS = {
    "manual": ("Policy_评价标准建议2026", "手册原文·评价标准建议2026附件一【标准原文】"),
    "na": ("Policy_2026版55项", "R-N定性型·大王2026-11-19已批不做数值分档（决策讨论v2 §一决策点E）"),
    "simulated": ("Policy_大王定档20261130", "模拟评价等级·大王2026-11-30定档【非标准原文】"),
}


def load_names() -> dict[int, str]:
    d = yaml.safe_load(YAML.read_text(encoding="utf-8"))
    items = d if isinstance(d, list) else d.get("indicators", d.get("items", []))
    return {(it.get("seq") or it.get("id")): (it.get("name") or it.get("label")) for it in items}


def build() -> Graph:
    names = load_names()
    g = Graph()
    g.bind("ur", UR, override=True)
    g.bind("rdfs", RDFS_NS)
    for seq, cat, direction, unit, bands, note in ROWS:
        name = names.get(seq)
        assert name, f"指标{seq} 名称在 yaml 缺失"
        rid = f"ER_N{seq}"
        er = UR[rid]
        g.add((er, RDF.type, UR.EvaluationRule))
        g.add((er, RDFS.label, Literal(
            f"指标{seq}{name}评价规则【{BASIS[cat][1]}】", lang="zh")))
        g.add((er, UR.evaluates, UR[f"Indicator_{seq}"]))
        g.add((er, UR.evaluationMethod, UR.EvaluationMethod_直接比较))
        if cat == "na":
            g.add((er, UR.evaluationOutput, UR.EvaluationOutput_不适用))
            continue
        g.add((er, UR.evaluationOutput, UR.EvaluationOutput_四级等级))
        ref = UR[f"ERef_N{seq}"]
        g.add((er, UR.usesReference, ref))
        g.add((ref, RDF.type, UR.EvaluationReference))
        g.add((ref, RDFS.label, Literal(
            f"指标{seq}{name}四档参考【{BASIS[cat][1]}】", lang="zh")))
        g.add((ref, UR.appliesToScale, UR.SpatialScale_DistrictScale))
        g.add((ref, UR.basedOn, UR[BASIS[cat][0]]))
        g.add((ref, UR.direction, Literal(direction, lang="zh")))
        g.add((ref, UR.forIndicator, UR[f"Indicator_{seq}"]))
        g.add((ref, UR.sourceScope, Literal(BASIS[cat][1] + f"；量纲 {unit}", lang="zh")))
        if note:
            g.add((ref, RDFS.comment, Literal(note, lang="zh")))
        for label, lo, hi, incl_lo, incl_hi in bands:
            b = UR[f"RB_N{seq}_{label}"]
            g.add((ref, UR.hasRatingBand, b))
            g.add((b, RDF.type, UR.RatingBand))
            g.add((b, UR.bandLabel, Literal(label, lang="zh")))
            if lo is not None:
                g.add((b, UR.bandLower, Literal(float(lo))))
            if hi is not None:
                g.add((b, UR.bandUpper, Literal(float(hi))))
            g.add((b, UR.includeLower, Literal(bool(incl_lo))))
            g.add((b, UR.includeUpper, Literal(bool(incl_hi))))
    return g


def verify(g: Graph) -> bool:
    ok = True
    def chk(cond: bool, msg: str) -> None:
        nonlocal ok
        print(("  [OK] " if cond else "  [FAIL] ") + msg)
        ok = ok and cond
    seqs = [r[0] for r in ROWS]
    chk(len(seqs) == 19 and len(set(seqs)) == 19, f"覆盖 19 项且编号唯一（实测 {len(seqs)}）")
    chk(set(seqs) == {19,20,21,22,23,24,25,26,29,36,40,41,43,45,46,47,50,54,55},
        "19 项清单与第二步盘点一致")
    chk(len(set(g.subjects(UR.evaluates, None))) == 19,
        f"EvaluationRule 覆盖 19 项（实测 {len(set(g.subjects(UR.evaluates, None)))}）")
    na = [s for s in seqs if dict((r[0], r[1]) for r in ROWS)[s] == "na"]
    chk(len(na) == 6 and all(UR[f"EvaluationOutput_不适用"] in set(g.objects(UR[f"ER_N{s}"], UR.evaluationOutput)) for s in na),
        f"6 项不适用输出正确（{sorted(na)}）")
    chk(not any(g.value(UR[f"ER_N{s}"], UR.hasRatingBand) for s in na), "不适用项不建 RatingBand")
    nb = len(set(g.subjects(RDF.type, UR.RatingBand)))
    chk(nb == 52, f"13 项有档 × 4 = 52 个 RatingBand（实测 {nb}）")
    labels = {str(o) for o in g.objects(None, UR.bandLabel)}
    chk(labels == FOUR_TIER, f"档位标签只用四档（实测 {sorted(labels)}）")
    chk(not (labels & THREE_TIER), "三档配建分类未混入")
    # 半开区间负向：每项 4 档不得出现相邻重叠（同点同时落在两档）
    def hit(v, bands):
        return sum(1 for _, lo, hi, il, ih in bands
                   if (lo is None or v > lo or (il and v >= lo))
                   and (hi is None or v < hi or (ih and v <= hi)))
    overlap = []
    for seq, cat, _, _, bands, _ in ROWS:
        if not bands:
            continue
        pts = {float(x) for _, lo, hi, _, _ in bands for x in (lo, hi) if x is not None}
        pts |= {p + 0.001 for p in pts} | {p - 0.001 for p in pts}
        for v in pts:
            if v < 0:
                continue
            if hit(v, bands) > 1:
                overlap.append((seq, v))
                break
    chk(not overlap, f"半开区间无双命中（越界 {overlap}）")
    chk("\r" not in g.serialize(format="turtle"), "CRLF=0")
    return ok


def main() -> int:
    print("== 补档19项评价规则生成器 v1 ==")
    g = build()
    print("== 校验（断言前置写盘）==")
    if not verify(g):
        print("== 结论 == 断言失败，不写盘 ❌")
        return 1
    txt = g.serialize(format="turtle")
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        f.write(txt)
    print(f"  写出 {OUT.name}：{len(g)} 三元组 / CRLF={OUT.read_bytes().count(b'\r')}")
    print("== 结论 == 全部断言通过 ✅")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
