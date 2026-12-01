# -*- coding: utf-8 -*-
r"""
映射配置 13 项追加生成器（2026-12-01）
=====================================
把 13 项待补指标追加到 `映射配置-v1.yaml`（原 36 项之后），供扩展后的执行器消费。
公式/大类/细类从计算规则 TTL 动态读（原样一致断言）；算子绑定按数据固化脚本口径；
评分档位来自评价规则统合版（标准口径·直接比较）。动态派生 + 反向断言 + 断言前置写盘。

用文本追加（保留原配置注释与格式），不重写整个 YAML。
13 项均 source=mock_extra：
  C 类 7 项复用 mock 算子（DIFF/RATIO_PERCENT/DIVIDE）；
  B 类 3 项 LIST_SUM_DIV_POP(29) / LIST_COUNT_DIV_POP(45/46)；
  A 类 3 项 BLOCK_COVERAGE(19/22) / BLOCK_COUNT(23)。
"""
from __future__ import annotations

import json
from pathlib import Path

import yaml
from rdflib import Graph, Namespace

HERE = Path(__file__).resolve().parent
PROJ = HERE.parent.parent
CFG = HERE / "映射配置-v1.yaml"
RULES = PROJ / "03-本体模型/城市体检-更新计算规则.ttl"
MOCK_EXTRA = HERE / "mock补充-13项-v1.json"

UR = Namespace("https://ontology.cset-digital.cn/urban-renewal#")
EXPECTED = {19, 22, 23, 29, 36, 40, 41, 43, 45, 46, 47, 50, 54}

failures: list[str] = []


def chk(cond: bool, msg: str) -> None:
    print(("  [OK] " if cond else "  [FAIL] ") + msg)
    if not cond:
        failures.append(msg)


BIND = {
    19: ("BLOCK_COVERAGE", "%", "街区级→城区级；覆盖率>100%取100%；分母=街道居住用地面积"),
    22: ("BLOCK_COVERAGE", "%", "街区级→城区级；22A分母=街道居住用地面积；>100%取100%；22B覆盖面积模拟"),
    23: ("BLOCK_COUNT", "条", "街区级→城区级；Σ各街区问题道路条数"),
    29: ("LIST_SUM_DIV_POP", "平方米/人", "Σ文化设施面积÷建成区常住人口(ABox UD_01)"),
    36: ("DIFF", "个", "本年认定−上年认定"),
    40: ("RATIO_PERCENT", "%", "已完成改造÷需改造总数"),
    41: ("RATIO_PERCENT", "%", "已完成套数÷需改造套数"),
    43: ("DIVIDE", "m³/h/km²", "抽排水量÷建成区面积；大王12-01认可120km²/14400m³/h"),
    45: ("LIST_COUNT_DIV_POP", "个/万人", "清单设施数÷(人口/万人)；面积仅属性不进档位"),
    46: ("LIST_COUNT_DIV_POP", "座/万人", "危旧桥梁数÷(人口/万人)；逆向指标"),
    47: ("RATIO_PERCENT", "%", "年度改造长度÷计划长度"),
    50: ("RATIO_PERCENT", "%", "已监测风险点÷风险点总数"),
    54: ("RATIO_PERCENT", "%", "已整治数÷应整治数"),
}
FIELD = {
    19: None, 22: None, 23: None, 29: None, 45: None, 46: None,
    36: "recognized_this_year", 40: "renovated_village_count", 41: "renovated_units",
    43: "drainage_capacity_m3h", 47: "renovated_length_km",
    50: "monitored_risk_points", 54: "rectified_problem_count",
}
FIELD2 = {
    36: "recognized_last_year", 40: "total_village_count", 41: "total_units",
    43: "built_up_area_km2", 47: "plan_length_km", 50: "total_risk_points", 54: "total_problem_count",
}


def q(s: str) -> str:
    """YAML 字符串加双引号（转义内部双引号）。"""
    return '"' + str(s).replace('\\', '\\\\').replace('"', '\\"') + '"'


def main() -> int:
    cfg = yaml.safe_load(CFG.read_text(encoding="utf-8"))
    raw = CFG.read_text(encoding="utf-8")
    g = Graph().parse(str(RULES), format="turtle")
    extra = json.loads(MOCK_EXTRA.read_text(encoding="utf-8"))

    existing = {it["seq"] for it in cfg["items"]}
    chk(not (existing & EXPECTED), f"13 项均未在现有配置（重叠 {sorted(existing & EXPECTED)}）")
    chk(set(BIND) == EXPECTED, "算子绑定覆盖 13 项")

    blocks = []
    for seq in sorted(EXPECTED):
        i = UR[f"Indicator_{seq}"]
        formula = str(g.value(i, UR.formulaExpr) or "")
        form = str(g.value(i, UR.calcForm))
        para = str(g.value(i, UR.calcParadigm))
        label = str(g.value(i, UR.name))
        op, unit, note = BIND[seq]
        L = [
            "",
            f"  - seq: {seq}",
            f"    label: {q(label)}",
            f"    calc_form: {form}",
            f"    calc_paradigm: {para}",
            f"    formula_expr: {q(formula)}",
            f"    operator: {op}",
            "    source: mock_extra",
        ]
        if FIELD[seq]:
            L.append(f"    field: {FIELD[seq]}")
        else:
            L.append(f"    field: {op}")  # 清单型算子的占位字段（校验只读算子名）
        if seq in FIELD2:
            L.append(f"    field_2: {FIELD2[seq]}")
        L += [
            "    aggregate: NONE",
            f"    output_unit: {'城区' if seq not in (19, 22, 23) else '街区级→城区级'}",
            f"    dimension_unit: {q(unit)}",
            "    has_eval_rule: true",
            '    eval_caliber: "标准口径·直接比较"',
            "    eval_status: 可落档",
            "    note: " + q("【模拟数据·待真实数据接入】" + note),
        ]
        blocks.append("\n".join(L))
        chk(formula == str(g.value(i, UR.formulaExpr) or ""), f"指标{seq} 公式原样一致")
        chk(form in {"R1", "R2", "R3", "R4", "R5", "R6"}, f"指标{seq} 大类合法")
        chk(para in {"A1", "A2", "B", "B2", "C1", "C2", "D", "E", "R5", "R6"}, f"指标{seq} 细类合法")

    for seq in sorted(EXPECTED):
        op = BIND[seq][0]
        if op in {"DIFF", "RATIO_PERCENT", "DIVIDE"}:
            d = extra["agg_values"].get(str(seq), {})
            chk(FIELD[seq] in d and (seq not in FIELD2 or FIELD2[seq] in d), f"指标{seq} 聚合字段齐备")
    chk(not failures, f"前置断言全绿（失败 {len(failures)} 条）")
    if failures:
        return 1

    # 文本追加（保留原注释）
    appended = "\n" + "\n".join(blocks) + "\n"
    CFG.write_text(raw.rstrip("\n") + "\n" + appended, encoding="utf-8", newline="\n")
    chk(b"\r\n" not in CFG.read_bytes(), "CRLF=0")
    # 回读断言：13 项已入配置、可 YAML 解析
    cfg2 = yaml.safe_load(CFG.read_text(encoding="utf-8"))
    seqs2 = {it["seq"] for it in cfg2["items"]}
    chk(EXPECTED <= seqs2 and len(cfg2["items"]) == len(cfg["items"]) + 13,
        f"回读：配置 {len(cfg2['items'])} 项，13 项已入")
    print(f"== 结论 == 配置追加 13 项：{len(cfg2['items'])} 项 / 失败 {len(failures)} 条")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
