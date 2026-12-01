# -*- coding: utf-8 -*-
"""13 项待补指标填数模板生成器 v1（2026-11-30）

定位：第三步方案 A「无源登记」的交付物——给大王一张可直接填写的 Markdown 模板，
      填完即可机械转录为 mock输入-v1.json + 映射配置-v1.yaml（source: mock）。

纪律：
  1. 待补清单动态派生（55 项 YAML − 映射配置 36 项 − 不适用 6 项），反向断言 == 13 项预期集合；
     不写死清单、不把预期集合当数据源（曾两次因写死清单出事）。
  2. 计算口径（公式/分子/分母/单位）从计算规则 TTL 动态读；档位区间从评价规则统合版动态读；
     字段槽位（执行层绑定）手工定义，但断言字段数匹配算子、每项有档位。
  3. 断言前置写盘；UTF-8 + LF；不写真地名/真值，来源统一【模拟数据·待真实数据接入】。
  4. 引用编号一律带文件名 + 索引。
"""
from pathlib import Path
import re
import yaml
from rdflib import Graph, Namespace, URIRef

HERE = Path(__file__).resolve().parent
PROJ = HERE.parent
UR = Namespace("https://ontology.cset-digital.cn/urban-renewal#")

YAML_META = PROJ / "04-指标映射/55项指标.yaml"
CFG = HERE / "执行器/映射配置-v1.yaml"
CALC_TTL = PROJ / "03-本体模型/城市体检-更新计算规则.ttl"
EVAL_TTL = HERE / "评价规则实例/城市体检实例-评价规则-统合版.ttl"
OUT = HERE / "填数模板-13项待补-v1.md"

# 预期集合仅作反向断言，不作数据源
EXPECT = {19, 22, 23, 29, 36, 40, 41, 43, 45, 46, 47, 50, 54}

# 执行层字段槽位：(算子, [(字段名, 单位, 字段含义), ...], 评价换算说明)
# 字段名与现有 mock输入-v1.json 命名风格一致，填完可直接转录为 field / field_2。
FILL = {
    19: ("RATIO_PERCENT", [("covered_residential_area", "km²", "中学服务半径覆盖的居住用地面积"),
                           ("total_residential_area", "km²", "总居住用地面积")], "直接比较（结果即 %）"),
    22: ("RATIO_PERCENT", [("covered_residential_area", "km²", "公园绿化活动场地服务半径覆盖的居住用地面积"),
                           ("total_residential_area", "km²", "总居住用地面积")], "直接比较（结果即 %）"),
    23: ("VALUE", [("disorderly_road_count", "条", "存在乱停乱放车辆问题的道路数（整数）")], "直接比较（结果即条数）"),
    29: ("DIVIDE", [("cultural_facility_area_m2", "㎡", "公共文化设施建筑面积"),
                    ("permanent_population", "人", "常住人口数（口径见下注②）")], "直接比较（结果即 ㎡/人）"),
    36: ("DIFF", [("recognized_this_year", "个", "本年认定公布的各类保护对象数"),
                  ("recognized_last_year", "个", "上一年度认定公布数")], "直接比较（结果即增加个数）"),
    40: ("RATIO_PERCENT", [("renovated_village_count", "个", "当年完成改造城中村数"),
                           ("total_village_count", "个", "需改造城中村总数")], "直接比较（结果即 %）"),
    41: ("RATIO_PERCENT", [("renovated_units", "套(间)", "完成改造危旧房套(间)数"),
                           ("total_units", "套(间)", "需改造危旧房总套(间)数")], "直接比较（结果即 %）"),
    43: ("DIVIDE", [("drainage_capacity_m3h", "m³/h", "应急设施每小时抽排水量"),
                    ("built_up_area_km2", "km²", "建成区面积")], "直接比较（结果即 m³/h/km²）"),
    45: ("VALUE", [("dual_use_facility_count", "个", "具备条件的平急两用公共基础设施数（整数）")],
         "填个数；评价时 ÷64.05 换算为 个/万人（全市常住人口 640500÷10000）"),
    46: ("VALUE", [("dangerous_bridge_count", "座", "危旧状态（D/E 级）桥梁数（整数）")],
         "填座数；评价时 ÷64.05 换算为 座/万人（全市常住人口 640500÷10000）"),
    47: ("RATIO_PERCENT", [("renovated_length_km", "km", "年度更新改造燃气管网长度"),
                           ("plan_length_km", "km", "改造计划长度")], "直接比较（结果即 %）"),
    50: ("RATIO_PERCENT", [("monitored_risk_points", "个", "已监测的较大及以上风险点数"),
                           ("total_risk_points", "个", "较大及以上风险点总数")], "直接比较（结果即 %）"),
    54: ("RATIO_PERCENT", [("rectified_problem_count", "个", "已实施整治的问题数"),
                           ("total_problem_count", "个", "应整治问题总数")], "直接比较（结果即 %）"),
}


def sv(o):
    return str(o).split("#")[-1] if isinstance(o, URIRef) else str(o)


def chk(cond, msg):
    if not cond:
        raise AssertionError(msg)


def load():
    d = yaml.safe_load(YAML_META.read_text(encoding="utf-8"))
    meta = d if isinstance(d, list) else d.get("indicators", d.get("items", []))
    cfg = yaml.safe_load(CFG.read_text(encoding="utf-8"))
    configured = {int(i["seq"]) for i in cfg["items"]}

    g_eval = Graph()
    g_eval.parse(EVAL_TTL, format="turtle")
    na = set()
    for o in g_eval.subjects(UR.evaluationOutput, UR.EvaluationOutput_不适用):
        s = str(o)
        m = re.search(r"(?:_|N)(\d+)$", s)
        if m:
            na.add(int(m.group(1)))

    todo = sorted(set(int(i["seq"]) for i in meta) - configured - na)
    chk(todo == sorted(EXPECT), f"待补集合与预期不符：{todo} != {sorted(EXPECT)}")
    chk(set(FILL) == set(todo), f"字段槽位与待补集合不符：多 {set(FILL)-set(todo)} / 少 {set(todo)-set(FILL)}")

    g_calc = Graph()
    g_calc.parse(CALC_TTL, format="turtle")
    return {int(i["seq"]): i for i in meta}, todo, g_calc, g_eval


def bands_of(g_eval, seq):
    """从统合版动态读四档区间 + 方向 + 档位量纲 + 档位来源。"""
    rules = list(g_eval.subjects(UR.evaluates, UR[f"Indicator_{seq}"]))
    chk(len(rules) == 1, f"指标{seq} 评价规则数={len(rules)}，应为 1")
    ref = g_eval.value(rules[0], UR.usesReference)
    chk(ref is not None, f"指标{seq} 无 usesReference")
    direction = sv(g_eval.value(ref, UR.direction))
    based_on = sv(g_eval.value(ref, UR.basedOn))
    scope = sv(g_eval.value(ref, UR.sourceScope))
    m = re.search(r"量纲\s*(\S+)", scope)
    unit = m.group(1) if m else "【待核·量纲未标】"

    out = []
    for b in g_eval.objects(ref, UR.hasRatingBand):
        label = sv(g_eval.value(b, UR.bandLabel))
        lo = g_eval.value(b, UR.bandLower)
        hi = g_eval.value(b, UR.bandUpper)
        il = str(g_eval.value(b, UR.includeLower)).lower() == "true"
        ih = str(g_eval.value(b, UR.includeUpper)).lower() == "true"
        if lo is None and hi is None:
            continue
        if lo is None:
            txt = f"＜{sv(hi)}" if not ih else f"≤{sv(hi)}"
        elif hi is None:
            txt = f"≥{sv(lo)}" if il else f"＞{sv(lo)}"
        else:
            txt = f"{'[' if il else '('}{sv(lo)}, {sv(hi)}{']' if ih else ')'}"
        out.append((label, txt))
    order = {"很好": 0, "较好": 1, "一般": 2, "不足": 3}
    out.sort(key=lambda x: order.get(x[0], 9))
    chk(len(out) == 4, f"指标{seq} 档位数={len(out)}，应为 4")
    origin = "模拟定档" if "大王定档" in based_on else "标准原文"
    return direction, unit, out, origin


def build(meta, todo, g_calc, g_eval):
    origins = {seq: bands_of(g_eval, seq)[3] for seq in todo}
    std = [s for s in todo if origins[s] == "标准原文"]
    sim = [s for s in todo if origins[s] == "模拟定档"]
    lines = [
        "# 13 项待补指标填数模板（v1 · 2026-11-30 · 第三步方案 A）",
        "",
        "> **生成器**：`06-实例数据/_gen_填数模板_v1.py`（动态派生 13 项 · 断言前置 · 可重跑）  ",
        "> **用法**：在每项「请填」处把数值写进 `____` 或表格，并把 `- [ ]` 勾成 `- [x]`；",
        "> 填完发回本文件，老奴机械转录为 `mock输入-v1.json` + `映射配置-v1.yaml`（`source: mock`），不二次改口径。  ",
        "> **来源纪律**：本模板只造【模拟数据·待真实数据接入】；不写真地名、不写真值；",
        "> 模拟来源统一标【模拟数据·待真实数据接入】。",
        "",
        "## 一、填写须知（先读）",
        "",
        "1. **填原始量，不填最终值**：每项给 1–2 个字段槽位，填分子/分母原始数；覆盖率类执行器按"
        "「分子÷分母×100」自动算 %，差值类按「本年−上年」算。字段名与现有 `06-实例数据/执行器/mock输入-v1.json`"
        " 一致，填完直接转录为 `field` / `field_2`。",
        "2. **45/46 特殊换算**：填**个数/座数**（原始计数），档位量纲是「个/万人、座/万人」；"
        "评价时固定 ÷64.05（全市常住人口 640500÷10000，2025 年统计公报，见"
        "`06-实例数据/数据源状态表-v1.md` §二）。**不要把每万人值直接填进来**，否则会被再除一次。",
        "3. **29 分母口径【待核·需大王拍板】**：`03-本体模型/城市体检-更新计算规则.ttl` Indicator_29 的"
        "`denominatorExpr`=建成区常住人口；45/46 已定全市常住人口 640500。请定 29 用哪一个："
        "①建成区常住人口（填一个模拟值）；②全市常住人口 640500（与 45/46 统一）。本模板先留空由您填分母数。",
        "4. **六项不适用无需填**（`06-实例数据/数据源状态表-v1.md` §三）：20/21/24/25/26/55 为 R-N 定性型，"
        "`grade()` 直接返回「不适用」，不在本模板 13 项内。",
        "5. **档位仅作校验参考**：四档区间来自 `06-实例数据/评价规则实例/城市体检实例-评价规则-统合版.ttl`"
        f" 的 `ERef_Nxx`；本批 13 项中标准原文 {len(std)} 项（{'/'.join(map(str, std))}）、"
        f"模拟定档 {len(sim)} 项（{'/'.join(map(str, sim))}，【非标准原文】）。",
        "6. **预期落档（选填）**：填完可勾一个预期档位，转录后老奴用执行器实算落档与您的预期对账。",
        "7. **45/46 执行层改造预告**：当前执行器派生词表（"
        "`06-实例数据/执行器/_gen_执行器_v1.py` `EVAL_DERIVE_MODES`）只有「占比/均值/社区面积密度」，"
        "尚不支持「常住人口」分母。大王填完个数后，老奴转录时会给执行器补一个「常住人口」派生模式"
        "（分母固定 640500÷10000=64.05，得 个/万人、座/万人）——属执行层扩展，不改评价口径与档位。",
        "",
        "## 二、13 项待补指标（逐项填）",
        "",
    ]

    for seq in todo:
        m = meta[seq]
        calc = UR[f"Indicator_{seq}"]
        formula = sv(g_calc.value(calc, UR.formulaExpr)) or "【空·计算规则 TTL 未写公式】"
        num = g_calc.value(calc, UR.numeratorExpr)
        den = g_calc.value(calc, UR.denominatorExpr)
        unit = m.get("unit", "【待核】")
        op, fields, eval_note = FILL[seq]
        direction, band_unit, bands, origin = bands_of(g_eval, seq)

        lines += [
            f"### {seq} {m['name']}",
            "",
            f"- [ ] **已填**（填完勾选）",
            f"- **指标单位**：{unit}　|　**算子**：`{op}`　|　**方向**：{direction}",
            f"- **计算口径**（`03-本体模型/城市体检-更新计算规则.ttl` Indicator_{seq}）：{formula}",
        ]
        if num is not None:
            lines.append(f"  - 分子（`numeratorExpr`）：{sv(num)}")
        if den is not None:
            lines.append(f"  - 分母（`denominatorExpr`）：{sv(den)}")
        lines += [
            f"- **评价档位**（`城市体检实例-评价规则-统合版.ttl` ERef_N{seq}，量纲 {band_unit}，"
            f"档位来源={origin}{'，【非标准原文】' if origin == '模拟定档' else ''}）："
            + " / ".join(f"{lb} {tx}" for lb, tx in bands),
            f"- **评价换算**：{eval_note}",
            "",
            "| 字段名（转录为 `field`/`field_2`） | 请填数值 | 单位 | 字段含义 |",
            "| ---------------------------------- | -------- | ---- | -------- |",
        ]
        for fname, funit, fdesc in fields:
            lines.append(f"| `{fname}` | ____ | {funit} | {fdesc} |")
        lines += [
            "",
            "- 预期落档（选填，勾一个）：- [ ] 很好　- [ ] 较好　- [ ] 一般　- [ ] 不足",
            "- 备注（选填，如分母口径、模拟依据）：____",
            "",
        ]

    lines += [
        "## 三、填完如何交回",
        "",
        "1. 勾选每项「已填」并把数值写进表格；可在「备注」写明模拟依据（如「分母取 100 便于算 %」）。",
        "2. 发回本文件；老奴按「字段名→`field`/`field_2`」机械转录，重跑执行器与数据源状态表。",
        "3. 转录后逐项对账：实算值、落档、CSV 增量行；与您勾选的预期档位不符的项单独列出复核。",
        "",
        "## 四、验证",
        "",
        "- 待补集合 = 55 项 YAML − 映射配置 36 项 − 不适用 6 项 = 13 项（反向断言 == 预期集合）。",
        "- 每项字段槽位数匹配算子（VALUE=1，RATIO_PERCENT/DIVIDE/DIFF=2）；每项档位 4 档、方向/量纲有出处。",
        "- 断言前置写盘；UTF-8 / LF；不写真地名、不写真值。",
    ]
    return "\n".join(lines) + "\n"


def main():
    meta, todo, g_calc, g_eval = load()
    text = build(meta, todo, g_calc, g_eval)
    # 断言前置写盘
    chk(text.count("- [ ] **已填**") == 13, "模板已填勾选框数应为 13")
    chk("____" in text and "640500" in text, "模板应含填写位与分母口径")
    chk("哈密" not in text and "街道A" not in text and "iswan" not in text, "模板含敏感词")
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"生成：{OUT.name}（{len(todo)} 项待补，{len(text)} 字符）")
    print("待补项：", "、".join(f"{s} {meta[s]['name']}" for s in todo))


if __name__ == "__main__":
    main()
