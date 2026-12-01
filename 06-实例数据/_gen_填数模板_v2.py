# -*- coding: utf-8 -*-
"""13 项待补指标填数模板生成器 v2（2026-12-01 · 大王批注重做）

v1 → v2 变更（依据：大王 2026-12-01 对 `填数模板-13项待补-v1.md` 的 6 条批注）：
  1. 19/22/23 改「5 街区实体清单式」：街区级先算、城区级分子分母分别相加再相除，两级同用四档；
  2. 29/45/46 改「城区设施清单式」：给实体名称 + 建筑面积，不再只给两个聚合数；
  3. 36/40/41/47/50/54 保留大王已填数值（批注原样转录）；
  4. 43 两项按大王指令补值：建成区面积沿用项目 mock 120 km²、排水能力按住建公开要求模拟；
  5. 统一口径：样本市常住人口 640500 人（大王 2026-12-01 指令），29 分母【待核】消除。

纪律：动态派生 13 项 + 反向断言 + 负向测试 + 断言前置写盘；UTF-8/LF；
      不写真地名/真值；引用编号带文件名+索引；v1（含批注）留档，本版为准。
"""
from pathlib import Path
import re
import json
import yaml
from rdflib import Graph, Namespace, URIRef, RDFS

HERE = Path(__file__).resolve().parent
PROJ = HERE.parent
UR = Namespace("https://ontology.cset-digital.cn/urban-renewal#")

YAML_META = PROJ / "04-指标映射/55项指标.yaml"
CFG = HERE / "执行器/映射配置-v1.yaml"
CALC_TTL = PROJ / "03-本体模型/城市体检-更新计算规则.ttl"
EVAL_TTL = HERE / "评价规则实例/城市体检实例-评价规则-统合版.ttl"
ABOX = HERE / "abox/城市体检实例.ttl"
MOCK = HERE / "执行器/mock输入-v1.json"
OUT = HERE / "填数模板-13项待补-v2.md"

EXPECT = {19, 22, 23, 29, 36, 40, 41, 43, 45, 46, 47, 50, 54}
# 三类填法（反向断言并集 == 13 项）
CLASS_BLOCK = [19, 22, 23]          # 街区级实体清单
CLASS_FACILITY = [29, 45, 46]       # 城区级设施清单
CLASS_VALUE = [36, 40, 41, 43, 47, 50, 54]  # 城区级聚合数值（已填）
POP = 640500                        # 全市常住人口（统一口径）
POP_WAN = 64.05                     # 万人

# 大王 2026-12-01 批注已填数值（原样转录，出处：填数模板-13项待补-v1.md 各字段行）
FILLED = {
    36: {"recognized_this_year": 96, "recognized_last_year": 89},
    40: {"renovated_village_count": 18, "total_village_count": 25},
    41: {"renovated_units": 455, "total_units": 780},
    43: {"drainage_capacity_m3h": None, "built_up_area_km2": None},  # 运行时从项目源派生
    47: {"renovated_length_km": 90, "plan_length_km": 320},
    50: {"monitored_risk_points": 28, "total_risk_points": 35},
    54: {"rectified_problem_count": 24, "total_problem_count": 26},
}

# C 类字段说明（字段名, 单位, 含义）——与 v1 槽位一致，供转录
VALUE_FIELDS = {
    36: [("recognized_this_year", "个", "本年认定公布的各类保护对象数"),
         ("recognized_last_year", "个", "上一年度认定公布数")],
    40: [("renovated_village_count", "个", "当年完成改造城中村数"),
         ("total_village_count", "个", "需改造城中村总数")],
    41: [("renovated_units", "套(间)", "完成改造危旧房套(间)数"),
         ("total_units", "套(间)", "需改造危旧房总套(间)数")],
    43: [("drainage_capacity_m3h", "m³/h", "应急设施每小时抽排水量（老奴模拟建议）"),
         ("built_up_area_km2", "km²", "建成区面积（沿用指标30 mock 分母）")],
    47: [("renovated_length_km", "km", "年度更新改造燃气管网长度"),
         ("plan_length_km", "km", "改造计划长度")],
    50: [("monitored_risk_points", "个", "已监测的较大及以上风险点数"),
         ("total_risk_points", "个", "较大及以上风险点总数")],
    54: [("rectified_problem_count", "个", "已实施整治的问题数"),
         ("total_problem_count", "个", "应整治问题总数")],
}

# A 类实体清单列（清单列，街区级填；街区总居住用地面积每街区填一次）
BLOCK_COLS = {
    19: [("中学名称", "—"), ("建筑面积", "㎡"), ("覆盖居住用地面积", "km²")],
    22: [("公园绿化活动场地名称", "—"), ("占地面积", "㎡"),
         ("设施类型（枚举唯一）", "官方/行业调查；【待核·无标准词表，按地方实操填，如口袋公园/公园绿地/绿道】"),
         ("存在问题（枚举唯一，可为空）", "【待核·无标准词表，按地方实操填，可空】"),
         ("覆盖居住用地面积", "km²")],
    23: [("道路名称（存在乱停乱放）", "—")],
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

    g_eval = Graph(); g_eval.parse(EVAL_TTL, format="turtle")
    na = set()
    for o in g_eval.subjects(UR.evaluationOutput, UR.EvaluationOutput_不适用):
        m = re.search(r"(?:_|N)(\d+)$", str(o))
        if m:
            na.add(int(m.group(1)))
    todo = sorted(set(int(i["seq"]) for i in meta) - configured - na)
    chk(todo == sorted(EXPECT), f"待补集合与预期不符：{todo}")

    g_calc = Graph(); g_calc.parse(CALC_TTL, format="turtle")
    g_abox = Graph(); g_abox.parse(ABOX, format="turtle")

    # 5 街区动态派生（反向断言 == 5）
    blocks = []
    for s, code in g_abox.subject_objects(UR.code):
        c = str(code)
        if c.startswith("NB_"):
            label = str(g_abox.value(s, RDFS.label)) or f"街区{c.split('_')[1]}"
            blocks.append((c, label))
    blocks.sort()
    chk(len(blocks) == 5, f"街区数={len(blocks)}，应为 5（样本市 5 街区）")

    # 建成区面积：从 mock 指标30 built_up_area_km2 派生（有出处，不臆造）
    mock = json.loads(MOCK.read_text(encoding="utf-8"))
    area30 = mock["items"]["30"]["built_up_area_km2"]
    chk(float(area30) > 0, "mock 指标30 建成区面积应 > 0")
    FILLED[43]["built_up_area_km2"] = float(area30)
    # 排水能力：住建公开要求建成区每平方公里 ≥100 m³/h；取 120（档位"较好"区间内）模拟
    FILLED[43]["drainage_capacity_m3h"] = 120.0 * float(area30)

    groups = set(CLASS_BLOCK + CLASS_FACILITY + CLASS_VALUE)
    chk(groups == EXPECT and len(groups) == 13, "三类填法必须互斥覆盖 13 项")
    chk(set(FILLED) == set(CLASS_VALUE), "已填值字典必须与 C 类项一致")

    return {int(i["seq"]): i for i in meta}, todo, g_calc, g_eval, blocks


def bands_of(g_eval, seq):
    rules = list(g_eval.subjects(UR.evaluates, UR[f"Indicator_{seq}"]))
    chk(len(rules) == 1, f"指标{seq} 评价规则数={len(rules)}")
    ref = g_eval.value(rules[0], UR.usesReference)
    chk(ref is not None, f"指标{seq} 无参考值")
    based_on = sv(g_eval.value(ref, UR.basedOn))
    scope = sv(g_eval.value(ref, UR.sourceScope))
    m = re.search(r"量纲\s*(\S+)", scope)
    unit = m.group(1) if m else "【待核·量纲未标】"
    out = []
    for b in g_eval.objects(ref, UR.hasRatingBand):
        label = sv(g_eval.value(b, UR.bandLabel))
        lo, hi = g_eval.value(b, UR.bandLower), g_eval.value(b, UR.bandUpper)
        il = str(g_eval.value(b, UR.includeLower)).lower() == "true"
        ih = str(g_eval.value(b, UR.includeUpper)).lower() == "true"
        if lo is None and hi is None:
            continue
        if lo is None:
            tx = f"＜{sv(hi)}" if not ih else f"≤{sv(hi)}"
        elif hi is None:
            tx = f"≥{sv(lo)}" if il else f"＞{sv(lo)}"
        else:
            tx = f"{'[' if il else '('}{sv(lo)}, {sv(hi)}{']' if ih else ')'}"
        out.append((label, tx))
    order = {"很好": 0, "较好": 1, "一般": 2, "不足": 3}
    out.sort(key=lambda x: order.get(x[0], 9))
    chk(len(out) == 4, f"指标{seq} 档位数={len(out)}")
    origin = "模拟定档" if "大王定档" in based_on else "标准原文"
    band_text = " / ".join(f"{lb} {tx}" for lb, tx in out)
    return unit, band_text, origin


def band_line(seq, g_eval):
    unit, band_text, origin = bands_of(g_eval, seq)
    return (f"- **评价档位**（`城市体检实例-评价规则-统合版.ttl` ERef_N{seq}，量纲 {unit}，"
            f"来源={origin}{'，【非标准原文】' if origin == '模拟定档' else ''}）：{band_text}")


def calc_line(seq, g_calc):
    ind = UR[f"Indicator_{seq}"]
    f = sv(g_calc.value(ind, UR.formulaExpr)) or "【空】"
    num = g_calc.value(ind, UR.numeratorExpr)
    den = g_calc.value(ind, UR.denominatorExpr)
    s = f"- **计算口径**（`03-本体模型/城市体检-更新计算规则.ttl` Indicator_{seq}）：{f}"
    if num is not None:
        s += f"\n  - 分子：{sv(num)}"
    if den is not None:
        s += f"\n  - 分母：{sv(den)}"
    return s


PICK = "- 预期落档（选填，勾一个）：- [ ] 很好　- [ ] 较好　- [ ] 一般　- [ ] 不足"


def block_item(seq, meta, g_calc, g_eval, blocks):
    """A 类：5 街区实体清单 + 两级评价。"""
    name = meta[seq]["name"]
    unit = meta[seq]["unit"]
    cols = BLOCK_COLS[seq]
    lines = [
        f"### {seq} {name}", "",
        f"- [ ] **已填**（全部街区和城区级填完勾选）",
        f"- **指标单位**：{unit}　|　**层级**：街区级 → 城区级（两级各自落档，同一四档）",
        calc_line(seq, g_calc),
        band_line(seq, g_eval),
    ]
    if seq in (19, 22):
        lines += [
            "- **两级计算逻辑**（大王 2026-12-01 批注）：",
            "  - 街区级：该街区「Σ覆盖居住用地面积 ÷ 街区总居住用地面积 × 100%」→ 套四档；",
            "  - 城区级：**各街区分子先相加、分母再相加，然后相除**（Σ全部覆盖 ÷ Σ全部街区总居住 × 100%）→ 套四档；",
            "  - ⚠️ 城区级不是「各街区百分比再平均」——分子分母分别汇总后再除。",
        ]
    else:
        lines += [
            "- **两级计算逻辑**（大王 2026-12-01 批注）：",
            "  - 街区级：该街区问题道路条数（清单行数）→ 套四档；",
            "  - 城区级：Σ各街区问题道路条数 → 套四档。",
        ]

    lines += ["", f"#### 街区级清单（5 街区，行数不够可复制行）", ""]
    for code, label in blocks:
        lines += [f"**{label}**（`{code}`）", ""]
        head = "| " + " | ".join(c[0] for c in cols) + " |"
        sep = "| " + " | ".join("----" for _ in cols) + " |"
        lines += [head, sep]
        for _ in range(3 if seq in (19, 22) else 5):
            lines.append("| " + " | ".join("____" for _ in cols) + " |")
        if seq in (19, 22):
            lines += ["", f"> {label} 总居住用地面积（km²，每街区填一次）：____",
                      f"> {label} 级覆盖率 = ____ %；预期落档：- [ ] 很好 - [ ] 较好 - [ ] 一般 - [ ] 不足"]
        else:
            lines += ["", f"> {label} 问题道路数（条）：____；预期落档：- [ ] 很好 - [ ] 较好 - [ ] 一般 - [ ] 不足"]
        lines.append("")

    lines += ["#### 城区级汇总（老奴转录时按清单实算）", ""]
    if seq in (19, 22):
        lines += ["| 项 | 分子 Σ覆盖居住用地面积(km²) | 分母 Σ街区总居住用地面积(km²) | 覆盖率(%) | 落档 |",
                  "| ---- | ---- | ---- | ---- | ---- |",
                  "| 城区级（分子分母分别相加再相除） | ____ | ____ | ____ | ____ |"]
    else:
        lines += ["| 项 | Σ问题道路数(条) | 落档 |", "| ---- | ---- | ---- |", "| 城区级 | ____ | ____ |"]
    lines += ["", PICK,
              "- 备注（选填）：____", ""]
    return lines


def facility_item(seq, meta, g_calc, g_eval):
    """B 类：城区级设施清单。"""
    name = meta[seq]["name"]
    unit = meta[seq]["unit"]
    lines = [
        f"### {seq} {name}", "",
        "- [ ] **已填**（清单填完勾选）",
        f"- **指标单位**：{unit}　|　**层级**：城区级（清单实体汇总后落档）",
        calc_line(seq, g_calc),
        band_line(seq, g_eval),
    ]
    if seq == 29:
        lines += [
            f"- **分母（统一口径）**：全市常住人口 **{POP} 人**（大王 2026-12-01 指令）。"
            f"计算规则 TTL 原文为「建成区常住人口」，执行时按 {POP}；"
            "**是否同步改 `denominatorExpr` 属口径变更，需大王另行拍板【待核】**。",
            "- **计算**：Σ公共文化设施建筑面积(㎡) ÷ 640500 = ㎡/人 → 套四档（标准原文档位）。",
            "", "| 公共文化设施名称 | 建筑面积(㎡) |", "| ---- | ---- |",
        ]
    elif seq == 45:
        lines += [
            f"- **⚠️ 量纲坑（先读）**：指标结果是**个数（个）**=清单行数，档位量纲是 **个/万人**；"
            f"评价时 ÷{POP_WAN}（{POP}÷10000）。大王批注要的「建筑面积」作为设施属性记录，"
            "**不参与 45 的档位计算**（若想让面积参与，请批注另开指标）。",
            "- **计算**：清单行数（个） ÷ 64.05 = 个/万人 → 套四档。",
            "", "| 平急两用公共基础设施名称 | 建筑面积(㎡，属性记录，不进档位) |", "| ---- | ---- |",
        ]
    else:
        lines += [
            f"- **计算**：清单行数（座，危旧 D/E 级桥梁） ÷ {POP_WAN} = 座/万人 → 套四档（逆向指标）。",
            "", "| 危旧桥梁名称 | 危旧等级（D/E 级，选填） |", "| ---- | ---- |",
        ]
    for _ in range(10):
        lines.append("| ____ | ____ |" if seq != 23 else "| ____ |")
    lines += ["", f"- 汇总：实体数 = ____ {meta[seq]['unit']}；"
                  + (f"换算 = ____ {'㎡/人' if seq == 29 else '个/万人' if seq == 45 else '座/万人'}" if seq != 23 else ""),
              PICK, "- 备注（选填）：____", ""]
    return lines


def value_item(seq, meta, g_calc, g_eval):
    """C 类：聚合数值（大王已填 / 老奴模拟建议）。"""
    name = meta[seq]["name"]
    unit = meta[seq]["unit"]
    vals = FILLED[seq]
    lines = [
        f"### {seq} {name}", "",
        "- [x] **已填**（大王 2026-12-01 批注原样转录；43 除外见下）" if seq != 43 else
        "- [ ] **已填**（老奴已按批注补模拟建议值，请大王确认后勾选）",
        f"- **指标单位**：{unit}　|　**层级**：城区级",
        calc_line(seq, g_calc),
        band_line(seq, g_eval),
    ]
    if seq == 43:
        lines += [
            f"- **补值依据**（大王批注：①排水能力按样本市实际+网络调研模拟；②建成区面积「对话中应该已确定」）：",
            f"  - 建成区面积 = **{vals['built_up_area_km2']:g} km²**，出处 `06-实例数据/执行器/mock输入-v1.json` "
            "指标30 `built_up_area_km2`（原注「模拟分母取 120」）——项目内唯一建成区面积口径，"
            "**非官方真值【待核】**，如大王另有确定值请直接改。",
            f"  - 排水能力 = **{vals['drainage_capacity_m3h']:g} m³/h**，模拟依据：住建部门公开要求"
            "「建成区每平方公里应急排涝能力不低于 100 m³/h」（2026 年地方住建部门部署）；"
            f"取 120 m³/h/km²（档位「较好」区间）× {vals['built_up_area_km2']:g} km² = {vals['drainage_capacity_m3h']:g} m³/h。",
            f"  - 实算 = {vals['drainage_capacity_m3h']:g} ÷ {vals['built_up_area_km2']:g} = "
            f"{vals['drainage_capacity_m3h']/vals['built_up_area_km2']:.1f} m³/h/km² → 较好档。",
        ]
    lines += ["", "| 字段名（转录为 `field`/`field_2`） | 数值 | 单位 | 字段含义 |",
              "| ---- | ---- | ---- | ---- |"]
    for fname, funit, fdesc in VALUE_FIELDS[seq]:
        v = vals[fname]
        shown = f"{v:g}" if isinstance(v, float) else str(v)
        lines.append(f"| `{fname}` | {shown} | {funit} | {fdesc} |")
    lines += ["", PICK, "- 备注（选填）：____", ""]
    return lines


def build(meta, todo, g_calc, g_eval, blocks):
    origins = {s: bands_of(g_eval, s)[2] for s in todo}
    std = [s for s in todo if origins[s] == "标准原文"]
    sim = [s for s in todo if origins[s] == "模拟定档"]
    lines = [
        "# 13 项待补指标填数模板（v2 · 2026-12-01 · 大王批注重做）", "",
        "> **生成器**：`06-实例数据/_gen_填数模板_v2.py`（动态派生 13 项 · 断言前置 · 可重跑）  ",
        "> **本版为准**：v1（`填数模板-13项待补-v1.md`，含大王 2026-12-01 批注）留档；本版按批注重做填法。  ",
        f"> **统一口径**：样本市常住人口 **{POP} 人**（大王 2026-12-01 指令，全市口径；"
        "2025 年统计公报 64.05 万）。",
        "", "## 一、v1 → v2 变更（大王 2026-12-01 批注落地）", "",
        "| 项 | 批注要点 | v2 处置 |", "| ---- | ---- | ---- |",
        "| 19 | 街区尺度；按 5 街区给中学清单（名称/建筑面积/覆盖居住用地面积/街区总居住用地面积）；先街区后城区，分子分母分别相加再相除，两级同用四档 | 改 A 类街区清单式（§二） |",
        "| 22 | 同 19；另给公园场地名称/占地面积/设施类型/存在问题、覆盖居住用地面积、街区总面积 | 改 A 类街区清单式；两个枚举列标【待核·无标准词表】 |",
        "| 23 | 同 19，按街区给乱停乱放道路名称清单 | 改 A 类街区清单式 |",
        "| 29 | 给公共文化设施名称、建筑面积清单 | 改 B 类设施清单式；分母统一 640500 |",
        "| 45 | 给平急两用设施名称、建筑面积清单 | 改 B 类设施清单式；点明面积不进档位 |",
        "| 46 | 给危旧桥梁名称清单 | 改 B 类设施清单式 |",
        "| 36/40/41/47/50/54 | 大王已填数值 | 原样转录（§四） |",
        "| 43 | 排水能力老奴调研模拟；建成区面积「对话中应已确定」 | 补模拟建议值，标出处与【待核】（§四） |",
        "", "## 二、填写须知（先读）", "",
        "1. **三类填法**：A 类 19/22/23 = 5 街区实体清单（两级落档）；"
        "B 类 29/45/46 = 城区设施清单；C 类 36/40/41/43/47/50/54 = 聚合数值（已填/模拟）。",
        f"2. **统一口径**：凡涉及全市常住人口一律 **{POP} 人**（= {POP_WAN} 万人）；"
        "45/46 档位换算、29 分母均用此值。",
        "3. **街区**：用项目脱敏街区 A–E（ABox `NB_A`–`NB_E`），不写真地名。",
        f"4. **档位来源**：本批 13 项中标准原文 {len(std)} 项（{'/'.join(map(str, std))}）、"
        f"模拟定档 {len(sim)} 项（{'/'.join(map(str, sim))}，【非标准原文】）。",
        "5. **两级档位【待核·执行层】**：19/22/23 现在统合版档位只标 `appliesToScale=SpatialScale_DistrictScale`"
        "（城区尺度）；批注要求街区级也用同一四档。数值区间可复用，但转录时执行器需支持街区级落档——"
        "本轮只填数、不改执行器。",
        "6. **来源纪律**：全部【模拟数据·待真实数据接入】；不写真地名/真值；填完发回本文件，"
        "老奴机械转录为 `mock输入-v1.json` + `映射配置-v1.yaml`。",
        "", "## 三、待补项（按填法分组）", "",
        "### A 类 · 街区级实体清单（19/22/23）", "",
    ]
    for seq in CLASS_BLOCK:
        lines += block_item(seq, meta, g_calc, g_eval, blocks)

    lines += ["### B 类 · 城区级设施清单（29/45/46）", ""]
    for seq in CLASS_FACILITY:
        lines += facility_item(seq, meta, g_calc, g_eval)

    lines += ["### C 类 · 城区级聚合数值（36/40/41/43/47/50/54）", ""]
    for seq in CLASS_VALUE:
        lines += value_item(seq, meta, g_calc, g_eval)

    lines += [
        "## 四、填完如何交回", "",
        "1. A 类：填 5 街区清单 + 街区级覆盖率 + 城区级汇总；B 类：填设施清单 + 汇总；C 类：核对数值。",
        "2. 勾每项「已填」、可勾预期落档；发回本文件。",
        "3. 老奴转录：A 类新增街区级实体清单（执行器需扩展两级聚合）；B 类新增设施清单；"
        "C 类直接进 `mock输入-v1.json` + `映射配置-v1.yaml`（source: mock）。",
        "4. 转录后逐项对账实算值/落档/预期，不符项单列复核。",
        "", "## 五、验证", "",
        "- 待补集合 = 55 项 YAML − 配置 36 项 − 不适用 6 项 = 13 项（反向断言 == 预期集合）。",
        "- 三类填法互斥覆盖 13 项；街区 5 个动态派生；档位 4 档、量纲/来源有出处；断言前置写盘。",
        "- C 类 6 项大王批注数值原样转录；43 补值有出处并标【待核】；CRLF=0 / 敏感四查绿。",
    ]
    return "\n".join(lines) + "\n"


def main():
    meta, todo, g_calc, g_eval, blocks = load()
    text = build(meta, todo, g_calc, g_eval, blocks)
    # 断言前置写盘
    chk(text.count("### ") >= 13, "模板应含 13 个填数项小节")
    chk(all(f"**{lab}**" in text for _, lab in blocks), "应含 5 街区清单（A–E 每个至少一处）")
    chk(f"{POP} 人" in text and "640500" in text, "统一口径 640500 未落模板")
    for seq, vals in FILLED.items():
        for v in vals.values():
            if v is None:
                continue
            s = f"{v:g}" if isinstance(v, float) else str(v)
            chk(s in text, f"指标{seq} 已填值 {s} 丢失")
    chk(not any(w in text for w in ["哈密", "街道A", "C:\\Users", "iswan"]), "模板含敏感词")
    chk("\r" not in text, "模板含 CRLF")
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"生成：{OUT.name}（{len(todo)} 项，{len(text)} 字符，5 街区，统一口径 {POP}）")
    print("分组：A 街区清单", CLASS_BLOCK, "| B 设施清单", CLASS_FACILITY, "| C 聚合值", CLASS_VALUE)


if __name__ == "__main__":
    main()
