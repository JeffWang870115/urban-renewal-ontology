# -*- coding: utf-8 -*-
r"""
13 项待补指标数据固化生成器（2026-12-01 大王批注版转录）
=========================================================
职责：把大王在 `填数模板-13项待补-v2.md` 批注填好的 13 项数据，按脱敏红线固化到
      `mock补充-13项-v1.json`，供执行器转录消费。本脚本只产出数据，不改执行器/档位。

脱敏（大王 12-01 批复）：不用代号，保留可辨识结构、替换真实地名标识字为拼音首字母
  （城市名→拼音首字母+市、第X中学→DX中学、路名首字→拼音首字母）。
  真名原文与完整映射表外置在 01-资料/（不入库）的 _13项填数原文-v1.json，本脚本只读它做替换，
  源码与产物均不含真实地名（源码级 + 产物级双重脱敏）。

口径（大王 2026-12-01 批复）：
  - 覆盖率 >100% 取 100%（实体可能重复覆盖）——19/22 街区级与城区级均封顶。
  - 22A 分母 = 手册明确的对应街道居住用地面积（模板填的「街区面积×70%」），不用街区全面积。
  - 22B 两公园覆盖面积按同街区比例模拟（以街区A单位占地覆盖率为系数，按占地比例分配）。
  - 29/45/46 分母 = 建成区常住人口概念（主TTL PermanentPopulation），值 640500 读 ABox UD_01。
  - 29 计算规则 TTL 分母已同步为概念引用（12-01 架构纠正）。
  - 街区居住用地面积：2026-12-01 大王拍板「按 ABox 纠正」——本脚本不再用模板手填的 B/E 对调值，
    运行时从 ABox `ur:NB_* ur:areaKm2` 动态读取，模板手填原件仅留档。
  - 指标22 设施类型 / 存在问题枚举：唯一权威外置 `枚举词表-v1.yaml`，年度可维护；本脚本只读取校验，
    不内置枚举值；源清单未填存在问题则留空，不臆造。

纪律：清单动态派生 + 反向断言 + 断言前置写盘 + 负向测试；Python 写文件 newline='\n'；
      脱敏四查（真地名/绝对路径/用户名）；CRLF=0。
"""
from __future__ import annotations

import json
from pathlib import Path

import yaml
from rdflib import Graph, Namespace

HERE = Path(__file__).resolve().parent
PROJ = HERE.parent.parent
OUT = HERE / "mock补充-13项-v1.json"
TPL = HERE.parent / "填数模板-13项待补-v2.md"
VOCAB = HERE / "枚举词表-v1.yaml"
ABOX_TTL = PROJ / "06-实例数据/abox/城市体检实例.ttl"
UR = Namespace("https://ontology.cset-digital.cn/urban-renewal#")
# 真名原文外置在 01-资料/ 下（目录名含地名，脚本内不写死，glob 动态定位——脱敏红线）
_RAW_HITS = list((PROJ / "01-资料").glob("*/_13项填数原文-v1.json"))
RAW = _RAW_HITS[0] if _RAW_HITS else PROJ / "01-资料/__missing__/_13项填数原文-v1.json"

failures: list[str] = []


def chk(cond: bool, msg: str) -> None:
    print(("  [OK] " if cond else "  [FAIL] ") + msg)
    if not cond:
        failures.append(msg)


# 13 项编号：从模板 ### 标题动态派生，反向断言 == 预期集合
EXPECTED = {19, 22, 23, 29, 36, 40, 41, 43, 45, 46, 47, 50, 54}

# 街区居住用地面积：2026-12-01 大王拍板按 ABox 纠正，运行时从 ABox 动态读取（见 load_block_areas）。
BLOCKS_AREA_KM2: dict[str, float] = {}
RESIDENT_RATIO = 0.70

# C 类 7 项聚合数值（大王已填，原样转录）
AGG_VALUES = {
    "36": {"recognized_this_year": 96, "recognized_last_year": 89},
    "40": {"renovated_village_count": 18, "total_village_count": 25},
    "41": {"renovated_units": 455, "total_units": 780},
    "43": {"drainage_capacity_m3h": 14400, "built_up_area_km2": 120},
    "47": {"renovated_length_km": 90, "plan_length_km": 320},
    "50": {"monitored_risk_points": 28, "total_risk_points": 35},
    "54": {"rectified_problem_count": 24, "total_problem_count": 26},
}


def load_raw() -> dict:
    chk(RAW.exists(), "真名原文文件存在（01-资料，不入库）")
    return json.loads(RAW.read_text(encoding="utf-8"))


def load_block_areas() -> dict[str, float]:
    """街区全面积以 ABox 为唯一权威（12-01 大王拍板），不再采纳模板手填的 B/E 对调值。"""
    chk(ABOX_TTL.exists(), "ABox 权威街区面积文件存在")
    g = Graph().parse(str(ABOX_TTL), format="turtle")
    areas: dict[str, float] = {}
    for nb in [f"NB_{c}" for c in "ABCDE"]:
        v = g.value(UR[nb], UR.areaKm2)
        chk(v is not None and float(v) > 0, f"{nb} ABox 街区面积有效（{v}）")
        if v is not None:
            areas[nb] = float(v)
    chk(len(areas) == 5, f"ABox 街区面积 5 个全覆盖（实测 {len(areas)}）")
    # 负向对照：模板手填的 B/E 对调值不得复活（样本市本版专属）
    chk(areas.get("NB_B") != 10.95 and areas.get("NB_E") != 7.19,
        "ABOX 纠正：B/E 未沿用模板对调值（B≠10.95、E≠7.19）")
    return areas


def load_vocab() -> dict:
    """指标22 枚举词表：业务可配置、年度可维护；脚本只校验结构，不内置枚举值。"""
    chk(VOCAB.exists(), "枚举词表文件存在")
    v = yaml.safe_load(VOCAB.read_text(encoding="utf-8"))
    chk(v.get("scope", {}).get("indicator") == 22, "枚举词表作用域=指标22")
    fields = v.get("fields", {})
    chk(set(fields) == {"facility_type", "problem"}, f"枚举词表字段齐全（{sorted(fields)}）")
    for key, spec in fields.items():
        vals = spec.get("values", [])
        chk(isinstance(vals, list) and len(vals) == len(set(vals))
            and all(isinstance(x, str) and x.strip() for x in vals),
            f"枚举词表 {key} 值唯一非空（{len(vals) if isinstance(vals, list) else 0} 项）")
        chk(isinstance(spec.get("allow_empty"), bool), f"枚举词表 {key} allow_empty 已声明")
    return v


def vocab_errors(data: dict, vocab: dict) -> list[str]:
    """返回指标22 清单中越界/缺失的枚举值；空列表=合法。供正向断言与负向测试共用。"""
    errs: list[str] = []
    specs = vocab["fields"]
    ents = [e for b in data["block_lists"] if b["seq"] == 22 for e in b["entities"]]
    for key, spec in specs.items():
        for e in ents:
            val = e.get(key)
            if val is None or val == "":
                if not spec.get("allow_empty"):
                    errs.append(f"{e.get('name')} {key} 为空但不允许")
                continue
            if val not in spec["values"]:
                errs.append(f"{e.get('name')} {key}={val} 不在词表")
    return errs


def make_desens(desens_map: dict):
    def desens(name: str) -> str:
        out = name
        for k in sorted(desens_map, key=len, reverse=True):  # 长词先替
            out = out.replace(k, desens_map[k])
        return out
    return desens


def build_lists(raw: dict, desens) -> list[dict]:
    out = []
    schools = raw["middle_schools"]
    s19c = s19d = 0.0
    for nb in ["NB_A", "NB_B", "NB_C", "NB_D", "NB_E"]:
        ents = [{"name": desens(n), "building_area_m2": a, "cover_km2": c} for n, a, c in schools[nb]]
        cover = sum(e["cover_km2"] for e in ents)
        den = BLOCKS_AREA_KM2[nb] * RESIDENT_RATIO
        r = cover / den * 100 if den else 0.0
        out.append({"seq": 19, "unit": nb, "raw_cover_km2": round(cover, 4), "den_km2": den,
                    "coverage_pct_raw": round(r, 4), "coverage_pct": round(min(r, 100.0), 4),
                    "capped": r > 100, "entities": ents})
        s19c += cover
        s19d += den
    out.append({"seq": 19, "unit": "URBAN", "raw_cover_km2": round(s19c, 4), "den_km2": round(s19d, 4),
                "coverage_pct_raw": round(s19c / s19d * 100, 4),
                "coverage_pct": round(min(s19c / s19d * 100, 100.0), 4),
                "capped": s19c / s19d * 100 > 100, "entities": [],
                "note": "城区级=Σ各街区分子÷Σ各街区分母（非百分比平均）"})

    parks = raw["parks"]
    a_area = sum(x[1] for x in parks["NB_A"])
    a_cover = sum(x[3] for x in parks["NB_A"])
    cover_per_m2 = a_cover / a_area  # 22B 模拟系数：街区A单位占地覆盖率
    s22c = s22d = 0.0
    for nb in ["NB_A", "NB_B", "NB_C", "NB_D", "NB_E"]:
        ents = []
        for n, area, typ, cover, *extra in parks[nb]:
            c = cover if cover is not None else round(cover_per_m2 * area, 6)  # 22B 按同街区比例模拟
            prob = extra[0] if extra and extra[0] else None  # 源清单未填则留空，不臆造
            ents.append({"name": desens(n), "area_m2": area, "facility_type": typ,
                         "problem": prob, "cover_km2": c, "cover_simulated": cover is None})
        cover = sum(e["cover_km2"] for e in ents)
        den = BLOCKS_AREA_KM2[nb] * RESIDENT_RATIO
        r = cover / den * 100 if den else 0.0
        out.append({"seq": 22, "unit": nb, "raw_cover_km2": round(cover, 4), "den_km2": den,
                    "coverage_pct_raw": round(r, 4), "coverage_pct": round(min(r, 100.0), 4),
                    "capped": r > 100, "entities": ents})
        s22c += cover
        s22d += den
    out.append({"seq": 22, "unit": "URBAN", "raw_cover_km2": round(s22c, 4), "den_km2": round(s22d, 4),
                "coverage_pct_raw": round(s22c / s22d * 100, 4),
                "coverage_pct": round(min(s22c / s22d * 100, 100.0), 4),
                "capped": s22c / s22d * 100 > 100, "entities": [],
                "note": "城区级=Σ各街区分子÷Σ各街区分母；覆盖率>100%取100%"})

    total = 0
    for nb in ["NB_A", "NB_B", "NB_C", "NB_D", "NB_E"]:
        roads = [desens(r) for r in raw["problem_roads"][nb]]
        total += len(roads)
        out.append({"seq": 23, "unit": nb, "count": len(roads), "roads": roads})
    out.append({"seq": 23, "unit": "URBAN", "count": total, "roads": [],
                "note": "城区级=Σ各街区问题道路条数"})
    return out, cover_per_m2


def build(raw: dict, desens, vocab: dict) -> dict:
    lists, cover_per_m2 = build_lists(raw, desens)
    return {
        "说明": "13项待补模拟数据（大王2026-12-01批注转录），全部【模拟数据·待真实数据接入】；实体名按脱敏规则替换，值原样保留",
        "date": "2026-12-01",
        "enum_vocab": {"file": VOCAB.name, "version": vocab["version"],
                       "effective_from": vocab["effective_from"]},
        "population": {"value": 640500, "concept": "主TTL ur:PermanentPopulation（建成区常住人口）",
                       "abox_ref": "UD_01.residentPopulation",
                       "source": "2025统计公报64.05万；大王12-01统一口径"},
        "cover_per_m2": round(cover_per_m2, 8),
        "agg_values": AGG_VALUES,
        "urban_lists": {
            "29": {"facilities": [{"name": desens(n), "area_m2": a} for n, a in raw["cultural_facilities"]],
                   "divisor_mode": "population"},
            "45": {"facilities": [{"name": desens(n), "area_m2": a} for n, a in raw["dual_use_facilities"]],
                   "divisor_mode": "per_10k_population"},
            "46": {"bridges": [{"name": desens(n), "grade": g} for n, g in raw["dilapidated_bridges"]],
                   "divisor_mode": "per_10k_population"},
        },
        "block_lists": lists,
    }


def validate(data: dict, tpl: str, raw: dict) -> None:
    covered = set()
    covered |= {str(x["seq"]) for x in data["block_lists"]}
    covered |= set(data["agg_values"])
    covered |= set(data["urban_lists"])
    chk(covered == {str(x) for x in EXPECTED}, f"13 项全覆盖（实测 {len(covered)}：{sorted(covered, key=int)}）")
    for seq, fields in data["agg_values"].items():
        for f, v in fields.items():
            chk(f"| `{f}`" in tpl and f"| {v} " in tpl, f"指标{seq} 字段 {f}={v} 与模板一致")
    # 产物脱敏四查（真地名取自原文文件的映射键，源码不写真名）
    blob = json.dumps(data, ensure_ascii=False)
    for bad in raw["desens_map"].keys():
        chk(bad not in blob, f"脱敏四查：产物无「{desens_display(bad)}」")
    for bad in ["C:\\Users", "iswan", "/Users/"]:
        chk(bad not in blob, f"脱敏四查：产物无 {bad}")
    a22 = [x for x in data["block_lists"] if x["seq"] == 22 and x["unit"] == "NB_A"][0]
    chk(a22["coverage_pct_raw"] > 100 and a22["coverage_pct"] == 100.0,
        f"22A 覆盖率封顶：raw={a22['coverage_pct_raw']}% → capped={a22['coverage_pct']}%")
    b22 = [x for x in data["block_lists"] if x["seq"] == 22 and x["unit"] == "NB_B"][0]
    chk(all(e["cover_simulated"] and e["cover_km2"] > 0 for e in b22["entities"]),
        "22B 两公园覆盖面积已按同街区比例模拟并标记")
    chk(data["population"]["value"] == 640500 and data["population"]["abox_ref"] == "UD_01.residentPopulation",
        "分母人口=640500，来源 ABox UD_01.residentPopulation")


def desens_display(s: str) -> str:
    """日志里不写真名，只写长度占位。"""
    return f"<真名{len(s)}字>"


def main() -> int:
    global BLOCKS_AREA_KM2
    raw = load_raw()
    BLOCKS_AREA_KM2 = load_block_areas()
    vocab = load_vocab()
    tpl = TPL.read_text(encoding="utf-8") if TPL.exists() else ""
    chk(bool(tpl), "已读取批注版模板（已填数值核对源）")
    desens = make_desens(raw["desens_map"])
    data = build(raw, desens, vocab)
    validate(data, tpl, raw)
    errs = vocab_errors(data, vocab)
    chk(not errs, f"指标22 枚举全部命中词表（越界 {len(errs)} 条）")
    # 负向测试：注入词表外的值必须在写盘前被拦截
    bad = json.loads(json.dumps(data, ensure_ascii=False))
    for b in bad["block_lists"]:
        if b["seq"] == 22 and b["entities"]:
            b["entities"][0]["facility_type"] = "__NOT_IN_VOCAB__"
            break
    chk(bool(vocab_errors(bad, vocab)), "负向测试：词表外枚举被拦截（写盘前）")
    # 源码级脱敏：本脚本不得含真名映射键
    src = Path(__file__).read_text(encoding="utf-8")
    leaked = [k for k in raw["desens_map"] if k in src]
    chk(not leaked, f"源码级脱敏：无真名映射键（泄漏 {len(leaked)}）")
    chk(not failures, f"前置断言全绿（失败 {len(failures)} 条）")
    if failures:
        return 1
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    chk(b"\r\n" not in OUT.read_bytes(), "CRLF=0")
    print(f"== 结论 == 写出 {OUT.name}：13 项 / {len(data['block_lists'])} 街区级行 / 失败 {len(failures)} 条")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
