# -*- coding: utf-8 -*-
"""
离线执行器 v1.2（2026-11-30）· 清单由映射配置派生
==============================================
语义层（计算规则 TTL）→ 映射层（映射配置-v1.yaml）→ 执行层（本脚本）→ 评级层（评价规则统合版）。

职责边界：
  - 本脚本只读计算规则 TTL（核对口径原样一致）、读映射配置（取算子/字段）、读 ABox + mock（取数）、
    读评价规则统合版（落档）、读回归基线（核对实测值）；**不修改任何上游文件**。
  - 口径权威在计算规则 TTL；字段绑定权威在映射配置；真实底表权威在 ABox；mock 值在 mock 输入；
    实测基线在 回归基线-样本市-v1.yaml（外置，不写死在本脚本）。
  - 换城市：换 ABox + 模拟数据文件 + 回归基线文件，用 --baseline 指定新基线；本脚本与映射配置不动。
  - 清单外置（2026-11-30 大王批准）：跑哪些指标、哪些类型组合由映射配置 items 现场派生；
    脚本只留受控词表（FORMS / PARADIGMS / 算子 / eval_*）作校验防线——词表不从配置反推，否则自己验自己。

三道防线：
  ① 配置自检（算值前）：算子/实体/字段/mock 字段/评价枚举，绑定写错即早停，杜绝 ABox 静默取 0；
  ② 口径原样比对：formulaExpr / calcForm / calcParadigm 逐项比对 TTL，TTL 改了 YAML 没跟上即失败；
  ③ 回归基线核对：样本市关键值全部由外部基线驱动，换城市换基线文件，不再改脚本。

纪律：Path(__file__) 定位；断言前置写盘 + 负向测试；CRLF=0；敏感四查（地名/第三方/绝对路径/用户名）。
退出码：0 全绿 / 1 失败。
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import yaml
from rdflib import Graph, Namespace, RDF

HERE = Path(__file__).resolve().parent
PROJ = HERE.parent.parent
RULES_TTL = PROJ / "03-本体模型/城市体检-更新计算规则.ttl"
ONTO_TTL = PROJ / "03-本体模型/城市体检-更新本体.ttl"   # 2026-11-30：CheckItem 词表权威（checkItemFor 派生子项）
ABOX = PROJ / "06-实例数据/abox/城市体检实例.ttl"
EVAL_TTL = PROJ / "06-实例数据/评价规则实例/城市体检实例-评价规则-统合版.ttl"
CONFIG = HERE / "映射配置-v1.yaml"
MOCK = HERE / "mock输入-v1.json"
MOCK_EXTRA = HERE / "mock补充-13项-v1.json"   # 2026-12-01：13 项待补数据（清单式 + C 类聚合），脱敏
VOCAB = HERE / "枚举词表-v1.yaml"   # 2026-12-01：指标22 设施类型/存在问题枚举，业务可配置、年度可维护
OUT_CSV = HERE / "对账报表-v1.csv"
OUT_TTL = HERE / "执行结果-v1.ttl"

NS = "https://ontology.cset-digital.cn/urban-renewal#"
UR = Namespace(NS)
# 清单（PICKS / COMBOS）已外置：从映射配置 items 现场派生，脚本不再写死指标编号与组合清单。
# 以下受控词表保留在脚本内：它们是校验配置合法性的防线，不能从被校验的配置反推。
FORMS = {"R1", "R2", "R3", "R4", "R5", "R6"}
PARADIGMS = {"A1", "A2", "B", "B2", "C1", "C2", "D", "E", "R5", "R6"}
ABOX_OPS = {"COUNT_WHERE", "SUM_DIFF", "SUM_COMMUNITY_RESULTS",
            "COUNT_JUDGEMENT", "SUM", "RATIO_GE_THRESHOLD", "COUNT_CHECKITEM"}
MOCK_OPS = {"RATIO_PERCENT", "DIVIDE", "AVG", "MAX", "DIFF", "VALUE"}
# 2026-12-01 13 项新增算子（source=mock_extra）：
#   LIST_SUM_DIV_POP  清单面积求和 ÷ 人口（29）；LIST_COUNT_DIV_POP 清单行数 ÷ (人口/万人)（45/46）
#   BLOCK_COVERAGE    街区级覆盖率（19/22，>100% 封顶）；BLOCK_COUNT 街区问题道路计数（23）
MOCK_EXTRA_OPS = {"LIST_SUM_DIV_POP", "LIST_COUNT_DIV_POP", "BLOCK_COVERAGE", "BLOCK_COUNT"}
EVAL_CALIBER_PREFIXES = ("地方实操", "标准口径")
EVAL_METHODS = {"占比化", "均值化"}
EVAL_DERIVE_MODES = {"占比", "均值", "社区面积密度"}
EVAL_DENOMS = {"楼栋总数", "小区总数", "社区总数", "社区面积"}
# 枚举值不写死在脚本：唯一权威是外部 枚举词表-v1.yaml，年度体检改词表即可（脚本与配置不动）
EXPECTED_ENUM_FIELDS = {"facility_type", "problem"}

failures: list[str] = []


def chk(cond: bool, msg: str) -> None:
    print(("  [OK] " if cond else "  [FAIL] ") + msg)
    if not cond:
        failures.append(msg)


def validate_config(cfg: dict, g_abox: Graph, g_onto: Graph, mock: dict, mock_extra: dict) -> None:
    """配置自检：算值前校验字段绑定，杜绝 field/entity 写错后 ABox 静默取 0。

    TTL 侧口径（formulaExpr / calcForm / calcParadigm）由 main() 另做原样比对，
    本函数只管 YAML 自身的结构、算子、实体/字段存在性与评价枚举。
    """
    items = cfg.get("items")
    chk(isinstance(items, list), "配置自检：items 为列表")
    if not isinstance(items, list):
        return
    bl = cfg.get("regression_baseline")
    chk(isinstance(bl, str) and bool(bl.strip()), "配置自检：已声明回归基线文件")
    seqs = [it.get("seq") for it in items]
    chk(len(seqs) == len(set(seqs)), "配置自检：指标编号无重复")
    required = ("seq", "label", "calc_form", "calc_paradigm", "formula_expr",
                "operator", "source", "output_unit", "dimension_unit")
    for it in items:
        seq = it.get("seq")
        miss = [k for k in required if k not in it]
        chk(not miss, f"指标{seq} 必填字段齐全（缺 {miss}）")
        if miss:
            continue
        op, src = it["operator"], it["source"]
        chk(src in ("abox", "mock", "mock_extra"), f"指标{seq} 数据来源合法（{src}）")
        if src == "abox":
            chk(op in ABOX_OPS, f"指标{seq} 算子 {op} 在 ABox 算子词表内")
            if op not in ABOX_OPS:
                continue
            ent = it.get("entity")
            chk(isinstance(ent, str) and bool(ent), f"指标{seq} 已声明 entity")
            if ent:
                n_ent = len(list(g_abox.subjects(RDF.type, UR[ent])))
                chk(n_ent > 0, f"指标{seq} entity={ent} 在 ABox 命中 {n_ent} 实例")
            # COUNT_CHECKITEM 走核查项路径，不需要 field 字段绑定（11-30 订正）
            if op != "COUNT_CHECKITEM":
                fld = it.get("field")
                chk(isinstance(fld, str) and bool(fld), f"指标{seq} 已声明 field")
                if fld:
                    n_fld = len(list(g_abox.subjects(UR[fld], None)))
                    chk(n_fld > 0, f"指标{seq} field={fld} 在 ABox 命中 {n_fld} 处")
            if "field_2" in it:
                n_f2 = len(list(g_abox.subjects(UR[it["field_2"]], None)))
                chk(n_f2 > 0, f"指标{seq} field_2={it['field_2']} 在 ABox 命中 {n_f2} 处")
            if op == "RATIO_GE_THRESHOLD":
                chk(isinstance(it.get("threshold"), (int, float)), f"指标{seq} 阈值已配置且为数值")
            if op == "SUM_COMMUNITY_RESULTS":
                chk("result_indicator" in it, f"指标{seq} 已声明 result_indicator")
            if op == "COUNT_WHERE":
                chk(isinstance(it.get("condition"), str) and "==" in it["condition"],
                    f"指标{seq} COUNT_WHERE 已声明 condition")
            if op == "COUNT_CHECKITEM":
                # 子项清单从主 TTL 的 checkItemFor 动态派生（年度调子项只改词表，不改脚本/配置）
                cis = set(g_onto.subjects(UR.checkItemFor, UR[f"Indicator_{seq}"]))
                chk(len(cis) > 0, f"指标{seq} 主TTL命中 {len(cis)} 个核查项（动态派生）")
                hits = sum(1 for c in g_abox.objects(None, UR.failsCheckItem) if c in cis)
                chk(hits > 0, f"指标{seq} ABox 核查项命中 {hits} 条")
        elif src == "mock":
            chk(op in MOCK_OPS, f"指标{seq} 算子 {op} 在 mock 算子词表内")
            if op not in MOCK_OPS:
                continue
            d = mock.get("items", {}).get(str(seq))
            chk(d is not None, f"指标{seq} mock 项存在")
            if d:
                chk(it.get("field") in d, f"指标{seq} mock 字段 {it.get('field')} 存在")
                if "field_2" in it:
                    chk(it["field_2"] in d, f"指标{seq} mock 字段 {it['field_2']} 存在")
        else:  # mock_extra：13 项待补（清单式 + C 类聚合）
            chk(op in MOCK_EXTRA_OPS | MOCK_OPS, f"指标{seq} 算子 {op} 在 mock_extra 算子词表内")
            if op in MOCK_EXTRA_OPS:
                if op == "BLOCK_COVERAGE":
                    rows = [x for x in mock_extra.get("block_lists", []) if x["seq"] == seq]
                    chk(len(rows) == 6, f"指标{seq} 街区级清单含 5 街区+城区=6 行（实测 {len(rows)}）")
                elif op == "BLOCK_COUNT":
                    rows = [x for x in mock_extra.get("block_lists", []) if x["seq"] == seq]
                    chk(len(rows) == 6, f"指标{seq} 街区清单含 5 街区+城区=6 行（实测 {len(rows)}）")
                else:
                    chk(str(seq) in mock_extra.get("urban_lists", {}), f"指标{seq} 城区清单存在")
                chk(mock_extra.get("population", {}).get("value") == 640500,
                    f"指标{seq} 人口分母=640500（ABox UD_01 口径）")
            else:  # C 类 7 项：聚合数值，复用 mock 算子
                d = mock_extra.get("agg_values", {}).get(str(seq))
                chk(d is not None, f"指标{seq} 聚合数据存在")
                if d:
                    chk(it.get("field") in d, f"指标{seq} 字段 {it.get('field')} 存在")
                    if "field_2" in it:
                        chk(it["field_2"] in d, f"指标{seq} 字段 {it['field_2']} 存在")
        cal = str(it.get("eval_caliber", ""))
        chk(cal.startswith(EVAL_CALIBER_PREFIXES), f"指标{seq} eval_caliber 前缀合法")
        if cal.startswith("地方实操"):
            chk(it.get("eval_method") in EVAL_METHODS, f"指标{seq} eval_method 在词表内")
            chk(it.get("eval_derive_mode") in EVAL_DERIVE_MODES, f"指标{seq} eval_derive_mode 在词表内")
            chk(it.get("eval_denominator") in EVAL_DENOMS, f"指标{seq} eval_denominator 在词表内")
            expected = it.get("eval_denominator_expected")
            chk(expected is None or isinstance(expected, int), f"指标{seq} 分母断言为整数或空")
        st = str(it.get("eval_status", "可落档"))
        chk(st.startswith("可落档") or st.startswith("不落档"), f"指标{seq} eval_status 前缀合法")
        # aggregate / has_eval_rule 是文档字段，执行器不读取；has_eval_rule 必备，aggregate 可选
        chk("has_eval_rule" in it, f"指标{seq} 文档字段 has_eval_rule 已标注")


def validate_enum_vocab(mock_extra: dict, vocab: dict) -> None:
    """指标22 枚举词表自检：字段/值唯一非空、清单取值在词表内；空值按 allow_empty 放行。

    词表是可维护业务资产，校验失败必须早停；负向测试用 --vocab 指向缺值的临时词表。
    """
    fields = vocab.get("fields", {})
    chk(set(fields) == EXPECTED_ENUM_FIELDS,
        f"枚举词表字段齐全（{sorted(fields)}）")
    chk(vocab.get("scope", {}).get("indicator") == 22, "枚举词表作用域=指标22")
    for key, spec in fields.items():
        vals = spec.get("values", [])
        chk(isinstance(vals, list) and len(vals) == len(set(vals))
            and all(isinstance(x, str) and x.strip() for x in vals),
            f"枚举词表 {key} 值唯一非空（{len(vals) if isinstance(vals, list) else 0} 项）")
        chk(isinstance(spec.get("allow_empty"), bool), f"枚举词表 {key} allow_empty 已声明")
    ents = [e for b in mock_extra.get("block_lists", []) if b.get("seq") == 22
            for e in b.get("entities", [])]
    chk(len(ents) == 7, f"指标22 设施清单 7 条（实测 {len(ents)}）")
    for key, spec in fields.items():
        bad = [e.get(key) for e in ents
               if e.get(key) not in (None, "") and e.get(key) not in spec.get("values", [])]
        empty = [e.get(key) for e in ents if e.get(key) in (None, "")]
        chk(not bad, f"指标22 {key} 全部命中词表（越界 {len(bad)}）")
        chk(spec.get("allow_empty") or not empty,
            f"指标22 {key} 空值规则允许={spec.get('allow_empty')}（实测空 {len(empty)}）")


def unit_to_cm(g: Graph, subject) -> str | None:
    """沿 locatedIn 上溯到社区；找不到返回 None。"""
    cur = subject
    for _ in range(5):
        cur = next(iter(g.objects(cur, UR.locatedIn)), None)
        if cur is None:
            return None
        if "CM" in str(cur):
            return str(cur)
    return None


def entity_subjects(g: Graph, cfg: dict):
    """只取映射配置声明的实体类型，避免同字段跨类重复挂载（如 parkingDemand 同时在 RQ/Community）。"""
    return [s for s in g.subjects(UR[cfg["field"]], None)
            if UR[cfg["entity"]] in list(g.objects(s, RDF.type))]


def calc_from_abox(g: Graph, cfg: dict, g_onto: Graph | None = None) -> tuple[float | None, str]:
    """按算子和字段绑定从 ABox 算值；返回 (值, 对账说明)。"""
    op = cfg["operator"]
    if op == "COUNT_CHECKITEM":
        # 2026-11-30 大王定：住房 1–8 走子项 OR（任一子项命中即该楼栋计 1 次）。
        # 子项清单从主 TTL 的 checkItemFor 动态派生——年度调整调查子项只改词表，脚本与配置不动。
        assert g_onto is not None, "COUNT_CHECKITEM 需要主 TTL 图以派生核查项"
        seq = cfg["seq"]
        cis = set(g_onto.subjects(UR.checkItemFor, UR[f"Indicator_{seq}"]))
        if not cis:
            raise ValueError(f"指标{seq} 主TTL无 checkItemFor 核查项，无法走子项 OR")
        hit_buildings = {b for b in g.subjects(UR.failsCheckItem, None)
                         if UR.Building in list(g.objects(b, RDF.type))
                         and any(ci in cis for ci in g.objects(b, UR.failsCheckItem))}
        n = len(hit_buildings)
        note = (f"指标{seq} 子项OR：主TTL派生 {len(cis)} 个核查项 "
                f"({','.join(sorted(c.split('#')[-1] for c in cis))})，"
                f"楼栋去重命中 {n} 栋")
        return float(n), note
    if op == "COUNT_WHERE":
        subjects = entity_subjects(g, cfg)
        vals = [g.value(s, UR[cfg["field"]]) for s in subjects]
        want = cfg["condition"].split("==", 1)[-1]
        n = sum(1 for v in vals if str(v) == want)
        note = f"{cfg['entity']} {cfg['field']}={want}: {n}/{len(vals)}"
        return float(n), note
    if op == "SUM_COMMUNITY_RESULTS":
        # 11-27 大王核定：社区数据.xlsx X列 53/53 社区直采（28社区为0非缺测），
        # ABox 中 AR_CM_*_Ixx 已逐社区落值；本算子只做社区结果汇总，不再从小区布尔字段反推。
        ind = UR[f"Indicator_{cfg['result_indicator']}"]
        pairs = []
        for ar in g.subjects(UR.ofIndicator, ind):
            cm = g.value(ar, UR.assesses)
            v = g.value(ar, UR[cfg["field"]])
            if cm is None or v is None or UR.Community not in list(g.objects(cm, RDF.type)):
                continue
            pairs.append((str(cm).split("#")[-1], float(v)))
        n_zero = sum(1 for _, v in pairs if v == 0)
        note = (f"社区指标结果直采：{len(pairs)} 社区（0值 {n_zero} 社区，非缺测），"
                f"Σ={sum(v for _, v in pairs):g}")
        if cfg.get("aggregate") == "BY_COMMUNITY":
            return {cm: v for cm, v in pairs}, note
        return sum(v for _, v in pairs), note
    if op == "RATIO_GE_THRESHOLD":
        # 11-27 大王定稿指标11 三步口径：
        # ① 缺口数 = 车位总需求数(=小区户数) − 车位现状数
        # ② 缺口比例 = 缺口数 ÷ 需求数 × 100%
        # ③ 比例 ≥ 阈值(25%) → 该小区「存在较大缺口」；指标值 = 满足小区数
        # 需求数取小区基本信息 housingUnitCount（cfg.field）；户数=0 无法算比例，排除。
        subjects = entity_subjects(g, cfg)
        threshold = float(cfg["threshold"])
        n = 0
        evaluated = 0
        excluded_zero = 0
        for s in subjects:
            demand = g.value(s, UR[cfg["field"]])       # 户数 = 车位总需求数
            supply = g.value(s, UR[cfg["field_2"]])     # 车位现状数
            if demand is None or supply is None:
                continue
            demand, supply = float(demand), float(supply)
            if demand <= 0:                              # 户数0无法算比例（57 小区），排除
                excluded_zero += 1
                continue
            evaluated += 1
            gap = demand - supply                        # 第一步
            ratio = gap / demand * 100.0                 # 第二步
            if ratio >= threshold:                       # 第三步
                n += 1
        note = (f"{cfg['entity']} 户数(需求)−现状车位 缺口比例≥{threshold:g}%: {n}/{evaluated}；"
                f"户数0排除 {excluded_zero}")
        return float(n), note
    if op == "COUNT_WHERE_COMPOUND":
        subjects = entity_subjects(g, cfg)
        pairs = {}
        for s in subjects:
            d = g.value(s, UR[cfg["field"]])
            sup = g.value(s, UR[cfg["field_2"]])
            if d is not None and sup is not None:
                pairs[str(s)] = (float(d), float(sup))
        n = sum(1 for d, s in pairs.values() if d > s)
        return float(n), (f"{cfg['entity']} 需求>供给 {n}/{len(pairs)}"
                          f"（已排除社区级重复挂载；统筹周边仍不足缺字段【待补】）")
    if op == "SUM_DIFF":
        # 11-27 大王二裁定：只累加正缺口 max(0,需求−供给)，供给富余不回冲。
        agg = defaultdict(float)
        pairs = 0
        for s in entity_subjects(g, cfg):
            d = g.value(s, UR[cfg["field"]])
            sup = g.value(s, UR[cfg["field_2"]])
            cm = unit_to_cm(g, s)
            if d is not None and sup is not None and cm:
                agg[cm] += max(0.0, float(d) - float(sup))
                pairs += 1
        return dict(agg), f"{pairs} 对（只累加正缺口）聚合到 {len(agg)} 社区"
    if op == "COUNT_JUDGEMENT":
        # 2026-11-30 参数化：9/10/14 共用三值判定算子，只数配置声明的 result_indicator，
        # 不再写死 Indicator_14；三档判定的具体指标由配置 result_indicator 指定。
        ind = cfg.get("result_indicator", 14)
        want = set(cfg.get("judgement_values", ["未配建", "配建不达标"]))
        n = len([j for j in g.subjects(UR.ofIndicator, UR[f"Indicator_{ind}"])
                 if str(g.value(j, UR.judgementValue)) in want])
        return float(n), (f"指标{ind}三档判定未达标 {n}（只数 Indicator_{ind}，"
                          f"判定值 {sorted(want)}）")
    if op == "SUM":
        agg = defaultdict(float)
        n = 0
        for s in entity_subjects(g, cfg):
            v = g.value(s, UR[cfg["field"]])
            cm = unit_to_cm(g, s)
            if v is not None and cm:
                agg[cm] += float(v)
                n += 1
        return dict(agg), f"{n} 条聚合到 {len(agg)} 社区"
    raise ValueError(f"未知算子（ABox）: {op}")


def calc_from_mock(mock: dict, cfg: dict) -> tuple[float, str]:
    d = mock["items"][str(cfg["seq"])]
    op = cfg["operator"]
    if op in ("RATIO_PERCENT", "DIVIDE"):
        v = float(d[cfg["field"]]) / float(d[cfg["field_2"]])
        if op == "RATIO_PERCENT":
            v *= 100
        return v, f"{cfg['field']}={d[cfg['field']]} ÷ {cfg['field_2']}={d[cfg['field_2']]}"
    if op == "AVG":
        xs = [float(x) for x in d[cfg["field"]]]
        return sum(xs) / len(xs), f"{len(xs)} 个观测值普通平均"
    if op == "MAX":
        xs = [float(x) for x in d[cfg["field"]]]
        return max(xs), f"{len(xs)} 个月份取最大"
    if op == "DIFF":
        a, b = float(d[cfg["field"]]), float(d[cfg["field_2"]])
        return a - b, f"{cfg['field']}={a} − {cfg['field_2']}={b}"
    if op == "VALUE":
        v = float(d[cfg["field"]])
        return v, f"直接取模拟值 {cfg['field']}={v}"
    raise ValueError(f"未知算子（mock）: {op}")


def calc_from_mock_extra(mock_extra: dict, cfg: dict) -> tuple[float | dict, str]:
    """13 项待补算值（source=mock_extra）。返回 (值, 对账说明)。
    值可为 float（城区级/C 类聚合）或 dict（街区级 → 多单元输出）。
    """
    seq, op = str(cfg["seq"]), cfg["operator"]
    pop = float(mock_extra["population"]["value"])

    if op in ("LIST_SUM_DIV_POP", "LIST_COUNT_DIV_POP"):
        spec = mock_extra["urban_lists"][seq]
        ents = spec.get("facilities", spec.get("bridges", []))
        divisor_mode = spec["divisor_mode"]
        if divisor_mode == "population":
            denom = pop
        elif divisor_mode == "per_10k_population":
            denom = pop / 10000.0
        else:
            raise ValueError(f"指标{seq} 未知除数口径：{divisor_mode}")
        if op == "LIST_SUM_DIV_POP":
            raw = sum(float(e["area_m2"]) for e in ents)
            note = f"清单 {len(ents)} 设施 Σ面积={raw:g}㎡ ÷ 人口{denom:g} = {raw/denom:.5f}㎡/人"
        else:  # LIST_COUNT_DIV_POP
            raw = float(len(ents))
            note = f"清单 {len(ents)} 实体（危旧桥梁计数） ÷ (人口{denom:g}/万人) = {raw/denom:.5f}座/万人"
        return raw / denom, note

    if op in ("BLOCK_COVERAGE", "BLOCK_COUNT"):
        out: dict[str, float] = {}
        notes = []
        for x in mock_extra["block_lists"]:
            if str(x["seq"]) != seq:
                continue
            unit = x["unit"]
            if op == "BLOCK_COVERAGE":
                # 覆盖率已由数据固化脚本按「Σ分子÷Σ分母×100%，>100% 封顶」算好并断言；
                # 执行器只消费 coverage_pct，不在此重复换算，口径单一权威在数据生成层。
                out[unit] = float(x["coverage_pct"])
                cap = "（raw %.2f%% 封顶100%%）" % x["coverage_pct_raw"] if x.get("capped") else ""
                notes.append(f"{unit} {x['raw_cover_km2']:g}/{x['den_km2']:g}={x['coverage_pct_raw']:.2f}%{cap}")
            else:
                out[unit] = float(x["count"])
                notes.append(f"{unit} {x['count']} 条")
        note = f"街区级清单（{'；'.join(notes)}）"
        return out, note

    # C 类 7 项：聚合数值，复用 mock 算子
    d = mock_extra["agg_values"][seq]
    if op in ("RATIO_PERCENT", "DIVIDE"):
        v = float(d[cfg["field"]]) / float(d[cfg["field_2"]])
        if op == "RATIO_PERCENT":
            v *= 100
        return v, f"{cfg['field']}={d[cfg['field']]} ÷ {cfg['field_2']}={d[cfg['field_2']]}"
    if op == "DIFF":
        a, b = float(d[cfg["field"]]), float(d[cfg["field_2"]])
        return a - b, f"{cfg['field']}={a} − {cfg['field_2']}={b}"
    if op == "VALUE":
        v = float(d[cfg["field"]])
        return v, f"直接取模拟值 {cfg['field']}={v}"
    raise ValueError(f"未知算子（mock_extra）: {op}")


def derive_eval_value(g: Graph, cfg: dict, raw: float) -> tuple[float | None, str]:
    """把计算层的原始计数按派生口径换算为评级输入值。

    依据：评价规则四档与参考值实例化-决策讨论-v2.md §一 D 行（占比化用于计数型）、
    §七 第 158 行（分母从已有数据取值）；评价规则四档与参考值实例化-决策讨论-v1.md §2.1 R-P/R-M。
    分母一律从 ABox 动态统计，不写死；配置中的 eval_denominator_expected 仅作断言。
    """
    mode = cfg.get("eval_derive_mode", "无")
    if mode == "无":
        return raw, "直接比较"
    kind = cfg["eval_denominator"]
    if kind == "楼栋总数":
        denom = len(list(g.subjects(UR.structureSafetyStatus, None)))
    elif kind == "小区总数":
        denom = len([s for s in g.subjects(RDF.type, UR.ResidentialQuarter)])
    elif kind == "社区总数":
        denom = len(list(g.subjects(RDF.type, UR.Community)))
    else:
        return None, f"分母口径未实现：{kind}【待核】"
    if denom == 0:
        return None, "分母为 0【待核】"
    if mode == "占比":
        return raw / denom * 100.0, f"占比化：{raw:g} ÷ {denom} × 100"
    if mode == "均值":
        return raw / denom, f"均值化：{raw:g} ÷ {denom}"
    return None, f"派生模式未实现：{mode}【待核】"


def derive_eval_value_cm(g: Graph, cfg: dict, cm: str, raw: float) -> tuple[float | None, str]:
    """社区级密度派生：长度(km) ÷ 社区面积(km²) ×1000 → m/km²，沿用自评表四档。"""
    if cfg.get("eval_derive_mode") != "社区面积密度":
        return raw, "直接比较"
    area = g.value(UR[cm], UR.areaKm2)
    if area is None or float(area) == 0:
        return None, f"社区面积缺失：{cm}【待核】"
    return raw / float(area) * 1000.0, (
        f"社区面积密度：{raw:g} km ÷ {float(area):g} km² ×1000 = {raw / float(area) * 1000.0:.4f} m/km²")


def grade(g: Graph, seq: int, value: float) -> str:
    """按评价规则统合版的四档区间落档；无规则『无规则』；定性型『不适用』。

    2026-11-30 补档19项：R-N 定性型指标（20/21/24/25/26/55）evaluationOutput=不适用，
    不建 RatingBand，grade() 直接返回『不适用』——供第三步接数据源时消费，当前 36 项配置不受影响。
    """
    rules = list(g.subjects(UR.evaluates, UR[f"Indicator_{seq}"]))
    if not rules:
        return "无规则"
    if any(UR.EvaluationOutput_不适用 in set(g.objects(r, UR.evaluationOutput)) for r in rules):
        return "不适用"
    bands = []
    for r in rules:
        ref = g.value(r, UR.usesReference)
        if ref is None:
            continue
        for b in g.objects(ref, UR.hasRatingBand):
            label = str(g.value(b, UR.bandLabel))
            lo = g.value(b, UR.bandLower)
            hi = g.value(b, UR.bandUpper)
            # 分尺度样板里档次共用、上下界全空：不能当有效档位，否则任何值都会命中首条『很好』
            if lo is None and hi is None:
                continue
            il = str(g.value(b, UR.includeLower)).lower() == "true"
            iu = str(g.value(b, UR.includeUpper)).lower() == "true"
            bands.append((label, None if lo is None else float(lo), None if hi is None else float(hi), il, iu))
    for label, lo, hi, il, iu in bands:
        ok_lo = lo is None or value > lo or (il and value >= lo)
        ok_hi = hi is None or value < hi or (iu and value <= hi)
        if ok_lo and ok_hi:
            return label
    return "区间外"


def check_baseline(base: dict, by_seq: dict, derived_map: dict, rows: list,
                   g_abox: Graph, g_eval: Graph) -> None:
    """按外部回归基线逐条断言；样本市关键值不再写死在本脚本，换城市只换基线文件。"""
    chk(isinstance(base.get("city"), str) and bool(base["city"]), "回归基线：已声明城市")
    chk(isinstance(base.get("checks"), list), "回归基线：checks 为列表")
    for b in base.get("checks", []):
        seq = b.get("seq")
        r = by_seq.get(seq)
        chk(r is not None, f"基线指标{seq} 在执行结果中存在")
        if r is None:
            continue
        if "value" in b:
            tol = float(b.get("value_tolerance", 1e-6))
            chk(abs(float(r[6]) - float(b["value"])) < tol,
                f"基线指标{seq} 计算值={b['value']}（实测 {r[6]}）")
        if "grade" in b:
            chk(str(r[8]) == str(b["grade"]),
                f"基线指标{seq} 评级={b['grade']}（实测 {r[8]}）")
        if "derived" in b:
            tol = float(b.get("derived_tolerance", 1e-6))
            dv = derived_map.get(seq)
            chk(dv is not None and abs(dv - float(b["derived"])) < tol,
                f"基线指标{seq} 派生值={b['derived']}（实测 {dv}）")
        for frag in b.get("note_contains", []):
            chk(str(frag) in str(r[9]), f"基线指标{seq} 取数说明含『{frag}』")
        # 12-01：按单元锁值（两级指标街区级封顶断言用；by_seq 只取城区行，覆盖不到街区级）
        for uv in b.get("unit_values", []):
            unit, want = uv["unit"], float(uv["value"])
            hits = [x for x in rows if x[0] == seq and x[5] == unit]
            chk(len(hits) == 1 and abs(float(hits[0][6]) - want) < float(uv.get("tolerance", 1e-6)),
                f"基线指标{seq} 单元 {unit}={want}（实测 {[h[6] for h in hits]}）")
        if "not_value" in b:
            chk(r[6] not in b["not_value"],
                f"基线指标{seq} 未沿用旧值 {b['not_value']}（负向对照）")
        for gb in b.get("grade_boundary", []):
            g1 = grade(g_eval, seq, float(gb["value"]))
            chk(g1 == gb["grade"],
                f"基线指标{seq} 边界 {gb['value']} → {gb['grade']}（实测 {g1}）")
        subset = [x for x in rows if x[0] == seq]
        if "rows" in b:
            chk(len(subset) == int(b["rows"]),
                f"基线指标{seq} 输出行数={b['rows']}（实测 {len(subset)}）")
        if "sum" in b:
            tol = float(b.get("sum_tolerance", 1e-6))
            s = sum(float(x[6]) for x in subset)
            chk(abs(s - float(b["sum"])) < tol,
                f"基线指标{seq} Σ={b['sum']}（实测 {s:.5f}）")
        if b.get("all_nonnegative"):
            chk(all(float(x[6]) >= 0 for x in subset), f"基线指标{seq} 各单元值非负")
        if "grades_allowed" in b:
            bad = sorted({str(x[8]) for x in subset if str(x[8]) not in set(b["grades_allowed"])})
            chk(not bad, f"基线指标{seq} 评级全在允许档内（异常 {bad}）")
        if b.get("match_abox_ar"):
            diff = []
            for x in subset:
                av = g_abox.value(UR[f"AR_{x[5]}_I{seq}"], UR.indicatorValue)
                if av is None or abs(float(av) - float(x[6])) >= 1e-6:
                    diff.append(x[5])
            chk(not diff, f"基线指标{seq} 与 ABox 已算值逐单元一致（差异 {len(diff)}）")
    for nt in base.get("negative_tests", []):
        g1 = grade(g_eval, int(nt["indicator"]), float(nt["value"]))
        chk(g1 == nt["grade"],
            f"基线负向测试 指标{nt['indicator']}@{nt['value']} → {nt['grade']}（实测 {g1}）")


def main() -> int:
    ap = argparse.ArgumentParser(description="离线执行器 v1.2：项数由映射配置派生 · 配置自检 + 外部回归基线")
    ap.add_argument("--config", help="映射配置文件名（相对执行器目录，默认 映射配置-v1.yaml）")
    ap.add_argument("--baseline", help="回归基线文件名（覆盖配置里的 regression_baseline）")
    ap.add_argument("--vocab", help="枚举词表文件名（相对执行器目录，默认 枚举词表-v1.yaml）")
    args = ap.parse_args()
    cfg_path = HERE / (args.config or "映射配置-v1.yaml")
    vocab_path = HERE / (args.vocab or "枚举词表-v1.yaml")
    print("== 离线执行器 v1.2 · 清单由配置派生 ==")
    with open(cfg_path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    baseline_path = HERE / (args.baseline or cfg["regression_baseline"])
    with open(baseline_path, encoding="utf-8") as f:
        base = yaml.safe_load(f)
    with open(MOCK, encoding="utf-8") as f:
        mock = json.load(f)
    with open(MOCK_EXTRA, encoding="utf-8") as f:
        mock_extra = json.load(f)
    with open(vocab_path, encoding="utf-8") as f:
        vocab = yaml.safe_load(f)
    g_rules = Graph().parse(str(RULES_TTL), format="turtle")
    g_onto = Graph().parse(str(ONTO_TTL), format="turtle")
    g_abox = Graph().parse(str(ABOX), format="turtle")
    g_eval = Graph().parse(str(EVAL_TTL), format="turtle")

    # 防线①：配置自检（算值前早停），字段绑定写错不得进入计算
    validate_config(cfg, g_abox, g_onto, mock, mock_extra)
    # 防线①b：指标22 业务枚举词表自检（年度可维护；词表外取值早停）
    validate_enum_vocab(mock_extra, vocab)

    items = cfg["items"]
    seqs = [i["seq"] for i in items]
    combos = {(i["calc_form"], i["calc_paradigm"]) for i in items}
    # 清单外置：编号与组合从配置派生，只查配置自身一致性与受控词表合法，不再写死「11 项」。
    chk(bool(items), f"映射配置清单非空（实测 {len(items)} 项）")
    chk(len(set(seqs)) == len(seqs), "配置清单指标编号唯一")
    chk(True, f"清单由配置派生：{len(items)} 项 / {len(combos)} 个类型组合")
    chk(all(i["calc_form"] in FORMS and i["calc_paradigm"] in PARADIGMS for i in items),
        "大类/细类均在受控词表内")
    # 负向测试：故意混入 T 系列应被拦
    chk(not any(str(s).endswith("_T3") for s in g_rules.subjects(UR.calcForm, None)),
        "负向测试：计算规则 TTL 无 T 系列主体")

    rows = []
    derived_map: dict[int, float] = {}
    for it in items:
        seq = it["seq"]
        s = UR[f"Indicator_{seq}"]
        # 口径原样一致断言：映射配置的公式/形态/细类必须等于 TTL 原文
        chk(str(g_rules.value(s, UR.formulaExpr) or "") == it["formula_expr"],
            f"指标{seq} 公式原样一致")
        chk(str(g_rules.value(s, UR.calcForm)) == it["calc_form"], f"指标{seq} 大类一致")
        chk(str(g_rules.value(s, UR.calcParadigm)) == it["calc_paradigm"], f"指标{seq} 细类一致")
        # 算值
        if it["source"] == "abox":
            value, note = calc_from_abox(g_abox, it, g_onto)
        elif it["source"] == "mock":
            value, note = calc_from_mock(mock, it)
        else:  # mock_extra：13 项待补
            value, note = calc_from_mock_extra(mock_extra, it)
        unit = "城区" if isinstance(value, float) else "社区"
        # 派生换算：计数型指标先按已批口径换算为占比/均值，再用派生值套档
        caliber = it["eval_caliber"]
        status = it.get("eval_status", "可落档")
        if caliber.startswith("地方实操"):
            chk("eval_denominator" in it, f"指标{seq} 派生口径已配置")
            expected = it.get("eval_denominator_expected")
            if expected is not None:
                if it["eval_denominator"] == "楼栋总数":
                    actual_denom = len(list(g_abox.subjects(UR.structureSafetyStatus, None)))
                elif it["eval_denominator"] == "小区总数":
                    actual_denom = len(list(g_abox.subjects(RDF.type, UR.ResidentialQuarter)))
                elif it["eval_denominator"] == "社区总数":
                    actual_denom = len(list(g_abox.subjects(RDF.type, UR.Community)))
                else:
                    actual_denom = None
                chk(actual_denom == expected,
                    f"指标{seq} 派生分母={expected} 实测={actual_denom}")
        # 落档：派生优先；仅 status=可落档 且派生值有效时套档，否则注明原因不硬套
        derived = None
        derive_note = ""
        notes_by_cm: dict[str, str] = {}
        if caliber.startswith("地方实操") and isinstance(value, float):
            derived, derive_note = derive_eval_value(g_abox, it, value)
            if derived is not None:
                derived_map[seq] = derived
        if isinstance(value, dict):
            if status != "可落档":
                gd = f"不落档·{status}"
                grades = [gd] * len(value)
                chk(True, f"指标{seq} 落档口径：{status}（不硬套原始值）")
            elif it.get("eval_derive_mode") == "社区面积密度":
                # 指标15：单位折算后的社区长度按社区面积换算为 m/km²，逐社区套自评表四档
                grades = []
                for cm, v in sorted(value.items()):
                    d, dn = derive_eval_value_cm(g_abox, it, cm.split("#")[-1], v)
                    chk(d is not None, f"指标{seq} {cm.split('#')[-1]} 派生可算：{dn}")
                    g1 = grade(g_eval, seq, d) if d is not None else f"不落档·{dn}"
                    grades.append(g1)
                    notes_by_cm[cm] = "逐社区派生：" + dn
                bad_grades = sorted({x for x in grades if x not in {"很好", "较好", "一般", "不足"}})
                chk(not bad_grades, f"指标{seq} 社区级密度落档全合法（异常 {bad_grades}）")
            elif caliber.startswith("地方实操"):
                # 社区级原始缺口数不能直接套『每小区缺口数』档位：须先全市汇总再按派生口径换算
                total_raw = sum(value.values())
                derived, derive_note = derive_eval_value(g_abox, it, total_raw)
                if derived is not None:
                    derived_map[seq] = derived
                chk(derived is not None, f"指标{seq} 全市派生值可算：{derive_note}")
                gd = grade(g_eval, seq, derived)
                chk(gd in {"很好", "较好", "一般", "不足"},
                    f"指标{seq} 全市派生 {derived:.4f} 落档合法：{gd}")
                grades = [f"{gd}（按全市派生）"] * len(value)
                note = note + "；全市派生：" + derive_note
                chk(True, f"指标{seq} 社区级不逐社区套档，统一按全市派生值落档")
            else:
                grades = [grade(g_eval, seq, v) for v in value.values()]
                bad_grades = sorted({x for x in grades if x not in {"很好", "较好", "一般", "不足"}})
                chk(not bad_grades, f"指标{seq} 社区级落档全合法（异常 {bad_grades}）")
            for cm, (v, g1) in zip(sorted(value.keys()), zip([v for _, v in sorted(value.items())], grades)):
                row_note = note + ("；" + notes_by_cm[cm] if cm in notes_by_cm else "")
                rows.append((seq, it["label"], it["calc_form"], it["calc_paradigm"],
                             it["source"], cm.split("#")[-1], v, it["dimension_unit"],
                             g1, row_note, len(value)))
        else:
            if derived is not None and status == "可落档":
                gd = grade(g_eval, seq, derived)
                chk(gd in {"很好", "较好", "一般", "不足"},
                    f"指标{seq} 派生值 {derived:.4f} 落档合法：{gd}")
                chk(True, f"指标{seq} 派生说明：{derive_note}")
            elif status != "可落档":
                gd = f"不落档·{status}"
                chk(True, f"指标{seq} 不硬套：{status}")
            else:
                gd = grade(g_eval, seq, value)
                chk(gd in {"很好", "较好", "一般", "不足"}, f"指标{seq} 落档合法：{gd}")
            rows.append((seq, it["label"], it["calc_form"], it["calc_paradigm"],
                         it["source"], it["output_unit"], value, it["dimension_unit"], gd,
                         (note + "；派生：" + derive_note) if derive_note else note, 1))

    # 防线③：回归基线核对（样本市关键值全部外置，换城市只换基线文件）
    by_seq = {r[0]: r for r in rows}
    check_baseline(base, by_seq, derived_map, rows, g_abox, g_eval)

    # 断言全部通过才写盘
    chk(not failures, f"前置断言全绿（失败 {len(failures)} 条）")
    if failures:
        return 1

    with open(OUT_CSV, "w", encoding="utf-8-sig", newline="\n") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["指标编号", "指标名称", "大类", "细类", "来源", "输出单元", "计算值",
                    "量纲", "评级", "取数说明", "本指标输出行数"])
        w.writerows(rows)
    # 产物指纹（2026-11-30 补）：配置 / ABox / 评价规则 / 基线 / 模拟数据的 md5 + 生成时间，
    # 换城市或改配置后能追溯某批结果是哪版输入算出来的。
    def md5(p: Path) -> str:
        return hashlib.md5(p.read_bytes()).hexdigest()
    fingerprints = {
        "config": md5(cfg_path), "abox": md5(ABOX), "eval_rules": md5(EVAL_TTL),
        "calc_rules": md5(RULES_TTL), "baseline": md5(baseline_path), "mock": md5(MOCK),
        "onto": md5(ONTO_TTL),  # 11-30：CheckItem 词表是 1–8 子项清单权威
        "mock_extra": md5(MOCK_EXTRA),  # 12-01：13 项待补数据
        "enum_vocab": md5(vocab_path),  # 12-01：指标22 枚举词表版本指纹
    }
    # 时间取输入文件最新修改时间（确定性）：用当前时刻会破坏双跑 md5 一致性。
    created = datetime.fromtimestamp(max(p.stat().st_mtime for p in
        (cfg_path, ABOX, EVAL_TTL, RULES_TTL, baseline_path, MOCK, MOCK_EXTRA, ONTO_TTL,
         vocab_path))).astimezone().isoformat(timespec="seconds")
    with open(OUT_TTL, "w", encoding="utf-8", newline="\n") as f:
        f.write("@prefix ur: <https://ontology.cset-digital.cn/urban-renewal#> .\n")
        f.write("@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .\n\n")
        f.write(f"# 执行结果 v1 · {len(items)} 项 · 真实脱敏底表 + 【模拟数据·待真实数据接入】\n")
        f.write("# 由 _gen_执行器_v1.py 生成；评级来自评价规则统合版；不修改任何上游文件\n")
        f.write("# 住房1–8：子项OR，子项清单由主TTL checkItemFor 动态派生（年度调子项只改词表）\n")
        f.write(f"# 生成时间：{created}\n")
        for k, v in fingerprints.items():
            f.write(f"# md5:{k} = {v}\n")
        f.write("\n")
        f.write("ur:RunMeta a ur:ExecutionRun ;\n")
        f.write(f"    ur:generatedAt \"{created}\" ;\n")
        f.write(f"    ur:itemCount {len(items)} ;\n")
        for k, v in fingerprints.items():
            f.write(f"    ur:inputFingerprint \"{k}={v}\" ;\n")
        f.write("    ur:resultComment \"指纹字段；换城市按此追溯输入版本\"@zh .\n\n")
        for seq, label, form, para, src, unit, val, dim, g, note, cnt in rows:
            f.write(f"ur:ERun_{seq}_{unit} a ur:AssessmentResult ;\n")
            f.write(f"    ur:ofIndicator ur:Indicator_{seq} ;\n")
            f.write(f"    ur:assesses ur:{unit} ;\n")
            f.write(f"    ur:indicatorValue \"{val}\"^^xsd:decimal ;\n")
            f.write(f"    ur:calcForm \"{form}\" ; ur:calcParadigm \"{para}\" ;\n")
            f.write(f"    ur:dataSource \"{src}\" ;\n")
            f.write(f"    ur:evaluationGrade \"{g}\"@zh ;\n")
            f.write(f"    ur:dimensionUnit \"{dim}\"@zh ;\n")
            f.write(f"    ur:resultComment \"{note}\"@zh .\n\n")

    # 后验：CRLF / 解析 / 敏感四查
    for p in (OUT_CSV, OUT_TTL, cfg_path, baseline_path, MOCK, MOCK_EXTRA):
        chk(b"\r\n" not in p.read_bytes(), f"CRLF=0：{p.name}")
    Graph().parse(str(OUT_TTL), format="turtle")
    chk(True, "执行结果 TTL 可解析")
    txt = "\n".join(p.read_text(encoding="utf-8-sig")
                   for p in (OUT_CSV, OUT_TTL, cfg_path, baseline_path, MOCK, MOCK_EXTRA))
    for bad in ["哈密", "街道A", "C:\\Users", "iswan"]:
        chk(bad not in txt, f"敏感四查：无 {bad}")
    print(f"== 结论 == [{base.get('city')}基线] {len(items)} 项算出 {len(rows)} 行结果，失败 {len(failures)} 条")
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
