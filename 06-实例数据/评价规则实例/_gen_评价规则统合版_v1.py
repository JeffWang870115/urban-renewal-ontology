# -*- coding: utf-8 -*-
"""
W-B09 评价规则 TTL 三合一统合生成器（2026-11-23，决策 10 落地）
================================================================
把现三份评价规则 TTL 统合为一份，统一 prefix，计数不失真。

四份源（只读，不覆盖；前三份仍被端到端实证/诊断导出脚本引用）：
  城市体检实例-评价规则.ttl        622 三元组  18 公开标准规则
  城市体检实例-占比化评价规则.ttl   891 三元组  18 地方实操规则 + 派生/实测（11-27 指标13补参考值+四档边界 +7）
  城市体检实例-分尺度样板.ttl        60 三元组   4 分尺度样板规则（ns1 前缀）
  城市体检实例-补档评价规则.ttl     541 三元组  19 项补档（2026-11-30 第二步：2 手册档 + 6 不适用 + 11 模拟档）
  ---- 合计 2114（0 重叠，11-30 实测；前三源合计 1573）

统合产物：城市体检实例-评价规则-统合版.ttl（**新文件名**，不覆盖被脚本引用的旧三份）

硬纪律（王大 11-23 拍板）：
  1. 只承载**四档评级**（很好/较好/一般/不足，城区指标）；严禁混入社区指标 14 的
     **三档配建分类**（未配建/配建不达标/达标）——负向测试拦。
  2. 不臆造：三份三元组全量并集，0 丢 0 改；档位/参考值/规则计数不动。
  3. 命名空间统一 ur: <https://ontology.cset-digital.cn/urban-renewal#>；
     消除分尺度样板的 ns1: 前缀。
  4. 只合并实例，不改 TBox；CRLF=0；Path(__file__)；断言前置写盘。
"""
from __future__ import annotations

from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, RDFS, XSD

HERE = Path(__file__).resolve().parent
SOURCES = [
    ("城市体检实例-评价规则.ttl", 622),
    ("城市体检实例-占比化评价规则.ttl", 891),
    ("城市体检实例-分尺度样板.ttl", 60),
    ("城市体检实例-补档评价规则.ttl", 541),  # 2026-11-30 补档19项
]
OUT = HERE / "城市体检实例-评价规则-统合版.ttl"

NS = "https://ontology.cset-digital.cn/urban-renewal#"
UR = Namespace(NS)
RDFS_NS = Namespace("http://www.w3.org/2000/01/rdf-schema#")
XSD_NS = Namespace("http://www.w3.org/2001/XMLSchema#")

# 三档配建分类词（IndicatorJudgement 专用），严禁混入评价规则 TTL
THREE_TIER = {"未配建", "配建不达标", "达标"}
FOUR_TIER = {"很好", "较好", "一般", "不足"}


def build() -> tuple[Graph, dict[str, int]]:
    merged = Graph()
    counts: dict[str, int] = {}
    union: set = set()
    for fname, expect in SOURCES:
        p = HERE / fname
        assert p.exists(), f"源 TTL 缺失：{fname}"
        g = Graph().parse(str(p), format="turtle")
        assert len(g) == expect, f"{fname} 三元组 {len(g)} ≠ 断言基线 {expect}"
        before = len(union)
        union |= set(g)
        added = len(union) - before
        assert added == expect, f"{fname} 与既有源重叠 {expect - added} 条（应为 0）"
        counts[fname] = expect
        print(f"  并入 {fname}: {expect} 三元组（0 重叠）")
    for t in union:
        merged.add(t)
    # 统一 prefix：清空后重绑（分尺度源用 ns1，此处消除）
    merged.namespace_manager.reset()
    merged.bind("ur", UR, override=True)
    merged.bind("rdfs", RDFS_NS)
    merged.bind("xsd", XSD_NS)
    return merged, counts


def verify(g: Graph, counts: dict[str, int]) -> bool:
    ok = True

    def chk(cond: bool, msg: str) -> None:
        nonlocal ok
        print(("  [OK] " if cond else "  [FAIL] ") + msg)
        ok = ok and cond

    # 1) 总三元组 = 2114（四份全量并集；11-30 补档19项 +541：前三源 1573 + 541）
    chk(len(g) == 2114, f"统合后三元组 {len(g)}（应 2114）")

    # 2) 五类实例计数不失真（11-30：补档 +19 规则 / +13 参考值 / +52 档位）
    expect = {"EvaluationRule": 59, "EvaluationReference": 53, "RatingBand": 182,
              "DerivedRatio": 18, "AssessmentResult": 18}
    for cls, n in expect.items():
        got = len(set(g.subjects(RDF.type, UR[cls])))
        chk(got == n, f"{cls} {got}（应 {n}）")

    # 3) 档位标签只用四档评级（禁止三档配建分类混入）
    labels = {str(o) for o in g.objects(None, UR.bandLabel)}
    bad = labels - FOUR_TIER
    chk(not bad, f"档位标签越界 {bad}（只允许四档评级）")

    # 4) 负向测试（精准判别）：三档配建分类**作为档位值/独立分类值**混入即失败。
    #    注意：指标 9/10/13/14 的正式名称天然含"未达标配建/未配建"（来自 yaml 正式指标名），
    #    属合法措辞，不能全文匹配误伤——红线针对的是把 IndicatorJudgement 三档塞进 RatingBand。
    standalone = sorted(str(o) for o in g.objects(None, None)
                        if isinstance(o, Literal) and str(o) in THREE_TIER)
    chk(not standalone, f"三档作为独立分类值混入 {standalone}（应空）")
    jv = list(g.triples((None, UR.judgementValue, None)))
    chk(not jv, f"judgementValue（配建分类属性）混入 {len(jv)} 条（应 0）")
    rdfs_label_hit = [str(o) for o in g.objects(None, UR.bandLabel) if str(o) in THREE_TIER]
    chk(not rdfs_label_hit, f"bandLabel 使用三档分类 {rdfs_label_hit}（应空）")

    # 5) 四档评级实际存在（正向：评级层非空）
    used = labels & FOUR_TIER
    chk(len(used) == 4, f"四档评级实际使用 {sorted(used)}")

    # 5b) 2026-11-30 补档19项：55 项全覆盖 + 6 项不适用输出
    evaluated = {int(str(o).split('_')[-1]) for o in g.objects(None, UR.evaluates)
                 if 'Indicator_' in str(o)}
    missing = [s for s in range(1, 56) if s not in evaluated]
    chk(not missing, f"55 项指标评价规则全覆盖（缺 {missing}）")
    na_out = set(g.subjects(UR.evaluationOutput, UR.EvaluationOutput_不适用))
    chk(len(na_out) == 6, f"不适用输出 6 项（实测 {len(na_out)}）")

    # 6) prefix 统一：序列化无 ns1
    txt = g.serialize(format="turtle")
    chk("ns1:" not in txt, "prefix 统一：ns1 前缀已消除")
    chk("ur:" in txt and rdfs_prefix_ok(txt), "ur:/rdfs: 前缀正确声明")
    chk("\r" not in txt, "CRLF=0")
    return ok


def rdfs_prefix_ok(txt: str) -> bool:
    return "@prefix rdfs:" in txt and "@prefix xsd:" in txt


def main() -> int:
    print("== W-B09 统合四份评价规则 TTL（含 11-30 补档19项）==")
    g, counts = build()
    print("== 校验（断言前置写盘）==")
    ok = verify(g, counts)
    if not ok:
        print("== 结论 == 断言失败，不写盘 ❌")
        return 1
    txt = g.serialize(format="turtle")
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        f.write(txt)
    n_cr = OUT.read_bytes().count(b"\r")
    print(f"  写出 {OUT.name}：{len(g)} 三元组 / {len(OUT.read_bytes())} 字节 / CRLF={n_cr}")
    print("== 结论 == 全部断言通过 ✅")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
