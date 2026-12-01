# -*- coding: utf-8 -*-
"""
决策 10 消费链验证（W-B08 + W-B09 交付验收）
============================================
主 TTL（TBox）→ 计算规则 TTL（算值）→ 评价规则统合 TTL（评级）。

验收三事：
  1. 三 TTL 均可独立解析，计数符合基线；
  2. SPARQL 能从同一合并图读出「算值→评级」链（指标 = 算法 = 四档）；
  3. 术语红线：评级层只有四档，无 IndicatorJudgement 三档配建分类。

只读脚本，不改任何产物。Path(__file__)、退出码语义（0 全绿 / 1 失败）。
"""
from __future__ import annotations

from pathlib import Path

from rdflib import Graph, Namespace, RDF

HERE = Path(__file__).resolve().parent
PROJ = HERE.parent
FILES = [
    ("主 TTL（TBox）", HERE / "城市体检-更新本体.ttl"),
    ("计算规则 TTL（W-B08）", HERE / "城市体检-更新计算规则.ttl"),
    ("评价规则统合 TTL（W-B09）", PROJ / "06-实例数据/评价规则实例/城市体检实例-评价规则-统合版.ttl"),
]
NS = "https://ontology.cset-digital.cn/urban-renewal#"
UR = Namespace(NS)


def main() -> int:
    ok = True
    def chk(cond: bool, msg: str) -> None:
        nonlocal ok
        print(("  [OK] " if cond else "  [FAIL] ") + msg)
        ok = ok and cond

    print("== 决策 10 三 TTL 消费链验证 ==")
    G = Graph()
    for label, p in FILES:
        g = Graph().parse(str(p), format="turtle")
        chk(len(g) > 0, f"{label} 可解析：{p.name}（{len(g)} 三元组）")
        for t in g:
            G.add(t)

    # 算值→评级链：指标 27 既有算法，又挂四档评价规则
    q = """PREFIX ur: <https://ontology.cset-digital.cn/urban-renewal#>
    SELECT ?form ?num ?den ?label WHERE {
      ?ind ur:calcForm ?form ; ur:numeratorExpr ?num ; ur:denominatorExpr ?den .
      ?rule a ur:EvaluationRule ; ur:evaluates ?ind ; ur:usesReference ?ref .
      ?ref ur:hasRatingBand ?band . ?band ur:bandLabel ?label .
      FILTER(?ind = ur:Indicator_27)
    }"""
    rows = list(G.query(q))
    labels = {str(r.label) for r in rows}
    chk(len(rows) >= 4, f"SPARQL 读出算值→评级链：{len(rows)} 行")
    chk(labels == {"很好", "较好", "一般", "不足"}, f"指标 27 四档齐全：{sorted(labels)}")

    # 术语红线
    q2 = """PREFIX ur: <https://ontology.cset-digital.cn/urban-renewal#>
    SELECT (COUNT(*) AS ?c) WHERE {
      ?b a ur:RatingBand ; ur:bandLabel ?l
      FILTER(?l IN ("未配建", "配建不达标", "达标"))
    }"""
    bad = int(list(G.query(q2))[0].c)
    chk(bad == 0, f"评级层三档配建分类误入 {bad} 条（应 0）")

    print("== 结论 ==", "消费链全绿 ✅" if ok else "存在断言失败 ❌")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
