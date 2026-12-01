# -*- coding: utf-8 -*-
"""
55 项数据源状态表生成器 v1（2026-11-30，第三步·方案 A：真数优先 + 无源登记）
============================================================================
定位：不造数。把 55 项指标的「数据源现状」动态派生为一张可批注状态表，
真数/模拟/不适用/待补四类分开；无源项逐项登记【待补】，供后续模拟整套数据
时按表填充（大王 2026-11-30 指令：计划模拟一整套完整数据）。

权威源（均只读，动态枚举，禁止写死清单）：
  - 04-指标映射/55项指标.yaml          → 55 项 seq/name/unit（唯一指标清单）
  - 06-实例数据/执行器/映射配置-v1.yaml → 36 项已配（source: abox / mock）
  - 06-实例数据/评价规则实例/城市体检实例-评价规则-统合版.ttl → 6 项不适用输出
  - 06-实例数据/城区29项真实结果值/     → 地方实测值【地方实操】（只标"有值"，不搬数值）

口径纪律：
  - 状态四类：已接真数（abox） / 模拟数据（mock） / 不适用（na） / 待补（无源）
  - 29/45/46 分母：建成区常住人口（概念=主 TTL `ur:PermanentPopulation`；值=ABox `UD_01.residentPopulation` 640500；数值取自 2025 统计公报全市口径，大王 12-01 统一按此作建成区基数，口径留痕）
  - 不臆造：地方实测值只标有无，不写入本表（脱敏红线：地方实测不入库）
  - 反向断言：55 项全覆盖、四类互斥、状态与源一致；断言前置写盘；CRLF=0
  - 2026-12-01 大王定：本轮不再纠结数据来源，真数 + 模拟共同构成样例数据集；模拟项明确标记即可
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml
from rdflib import Graph, Namespace, URIRef

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[0]
YAML = PROJ / "04-指标映射/55项指标.yaml"
CFG = HERE / "执行器/映射配置-v1.yaml"
EVAL = HERE / "评价规则实例/城市体检实例-评价规则-统合版.ttl"
OUT = HERE / "数据源状态表-v1.md"
UR = Namespace("https://ontology.cset-digital.cn/urban-renewal#")


def load_indicators() -> dict[int, dict]:
    d = yaml.safe_load(YAML.read_text(encoding="utf-8"))
    items = d["indicators"]
    return {int(it["seq"]): it for it in items}


def load_cfg() -> dict[int, dict]:
    c = yaml.safe_load(CFG.read_text(encoding="utf-8"))
    return {int(it["seq"]): it for it in c["items"]}


def load_na() -> set[int]:
    g = Graph().parse(str(EVAL), format="turtle")
    out = set()
    for o in g.subjects(UR.evaluationOutput, UR.EvaluationOutput_不适用):
        m = re.search(r"(?:_|N)(\d+)$", str(o))
        assert m, f"不适用项 URI 无法解析编号：{o}"
        out.add(int(m.group(1)))
    return out


def classify(seq: int, ind: dict, cfg: dict[int, dict], na: set[int]) -> tuple[str, str]:
    """返回 (状态, 说明)。四类互斥，优先级：不适用 > 已接真数 > 模拟 > 待补。"""
    if seq in na:
        return "不适用", "R-N 定性型，大王 2026-11-19 已批不做数值分档（评价输出=不适用）"
    if seq in cfg:
        c = cfg[seq]
        src = c.get("source")
        if src == "abox":
            return "已接真数", f"ABox 算子 {c.get('operator')}；{c.get('eval_derive_mode', '直接')} 换算落档"
        if src == "mock":
            return "模拟数据", f"operator={c.get('operator')}；【模拟数据·待真实数据接入】"
        if src == "mock_extra":
            return "模拟数据", f"operator={c.get('operator')}；13 项清单式补充（12-01 全量接入）·【模拟数据·待真实数据接入】"
        return "待补", f"配置 source 异常：{src!r}"
    return "待补", "无数据源、未进执行器（第二步已补档位，等待模拟数据接入）"


def main() -> int:
    inds = load_indicators()
    cfg = load_cfg()
    na = load_na()

    # 反向断言（前置写盘）
    assert len(inds) == 55, f"YAML 指标数 {len(inds)} ≠ 55"
    assert set(inds) == set(range(1, 56)), "YAML 编号非 1..55 连续"
    assert len(cfg) == 49, f"配置指标数 {len(cfg)} ≠ 49（36 项 + 12-01 补 13 项）"
    assert set(cfg) <= set(inds), "配置有 YAML 之外的编号"
    assert len(na) == 6, f"不适用项 {len(na)} ≠ 6"
    assert na <= set(inds), "不适用项有 YAML 之外的编号"

    rows = []
    for seq in range(1, 56):
        st, note = classify(seq, inds[seq], cfg, na)
        rows.append((seq, inds[seq]["name"], inds[seq].get("unit", ""), st, note))

    # 四类互斥 + 全覆盖断言
    assert len(rows) == 55 and len({r[0] for r in rows}) == 55
    from collections import Counter
    cnt = Counter(r[3] for r in rows)
    assert sum(cnt.values()) == 55
    print("状态分布:", dict(cnt))

    # 29/45/46 分母口径注：概念在主 TTL、值在 ABox（12-01 大王纠正「无全市常住人口概念」）
    denom = 640500
    denom_note = (f"建成区常住人口 {denom} 人（概念=主TTL ur:PermanentPopulation；值=ABox UD_01.residentPopulation）；"
                  "指标结果为数量（个/座），评价时按「个/万人、座/万人」换算输出等级")

    lines = [
        "# 55 项数据源状态表（v1.1 · 2026-11-30 立 / 2026-12-01 同步 49 项）",
        "",
        "> **生成器**：`_gen_数据源状态表_v1.py`（动态枚举 55 项 · 断言前置 · 可重跑）  ",
        "> **定位**：不造数。登记每项数据源现状，无源项标【待补】供后续模拟整套数据填充。  ",
        "> **口径**：真数优先（ABox）/ 模拟数据（mock）/ 不适用（na）/ 待补（无源）四类互斥。",
        "> **样例数据集口径（大王 2026-12-01）**：本轮借助样本市做本体研究不再纠结数据来源，大王给的真数与咱们构造的模拟数共同组成一套「真实数据 + 模拟数据」样例数据集；模拟项一律标【模拟数据·待真实数据接入】，真实项照实登记。公开脱敏红线不变。  ",
        "",
        "## 一、状态汇总",
        "",
        "| 状态 | 项数 | 说明 |",
        "| ---- | ---: | ---- |",
        f"| 已接真数（abox） | {cnt['已接真数']} | ABox 动态取数、算子可追溯 |",
        f"| 模拟数据（mock） | {cnt['模拟数据']} | 【模拟数据·待真实数据接入】，换 `mock输入-v1.json` / `mock补充-13项-v1.json` 即可替换 |",
        f"| 不适用（na） | {cnt['不适用']} | 定性型，无需数值数据源 |",
        f"| 待补（无源） | {cnt['待补']} | 无数据源、未进执行器，等待模拟数据接入 |",
        "",
        "## 二、29/45/46 分母口径（11-30 指令 / 12-01 概念纠正）",
        "",
        f"- **分母**：{denom_note}。",
        "- **概念/值分离**：主 TTL `ur:PermanentPopulation`（建成区常住人口）为概念权威；ABox `UD_01.residentPopulation`=640500 为值权威；计算规则 TTL 只引用概念。",
        "- **数值留痕**：640500 取自 2025 年样本市统计公报「全市」常住人口 64.05 万（城镇 49.41 万）；大王 12-01 统一按此作建成区基数，本项目不再使用「全市常住人口」概念。",
        "- **口径链**：指标结果数量（个/座）→ 评价时 ÷(建成区常住人口/10000) → 个/万人、座/万人 → 套四档。",
        "- 具体数值与来源索引见 `06-实例数据/评价规则实例/README-补档19项-v1.md` §四批注落地表。",
        "",
        "## 三、逐项清单（55 项）",
        "",
        "| 编号 | 指标名 | 单位 | 数据源状态 | 说明 |",
        "| ---: | ------ | ---- | ---------- | ---- |",
    ]
    for seq, name, unit, st, note in rows:
        lines.append(f"| {seq} | {name} | {unit} | {st} | {note} |")

    lines += [
        "",
        "## 四、待补项索引（供模拟数据接入）",
        "",
        "下列指标无数据源、未进执行器；模拟整套数据时按本表逐项填入 `mock输入-v1.json` "
        "并在 `映射配置-v1.yaml` 增加配置项（source: mock）：",
        "",
    ]
    pending = [f"{r[0]} {r[1]}" for r in rows if r[3] == "待补"]
    lines.append("、".join(pending) if pending else "无（49 项已接入执行器，6 项不适用）。")
    lines += [
        "",
        "## 五、模拟数据接入注意事项（填数前先读）",
        "",
        "- **28 新增各类体育场地面积**：指标结果是面积差（㎡），评价档位量纲为 ㎡/人"
        "（`城市体检实例-评价规则-统合版.ttl` ERef_I28 档位 0.1/0.2/0.3）；填数时按面积差给值，"
        "评价换算需再除常住人口，不要直接填 ㎡/人。",
        "- **49 存量应急避难场所改造个数**：指标结果是改造个数（个），但评价公式是"
        "「改造个数÷应改造个数」完成率（=100% 很好、其余不足，"
        "见 `README-补档19项-v1.md` §四表格第 49 行批注）；填数须给分子/分母两值，"
        "地方表虽有 2.33 ㎡/人 的「同义-已填」值（`06-实例数据/城区29项真实结果值/README-城区29项真实结果值-v1.md` §二），"
        "但那是【地方实操】且量纲不同，不能当真数直接接，模拟时按完成率口径另造。",
        "- **29/45/46**：29 分母为清单面积和 ÷ 建成区常住人口；45/46 结果为数量（个/座），评价换算分母固定取 640500 人（见 §二）。",
        "- **六项不适用**（20/21/24/25/26/55）：定性型，无需造数；`grade()` 直接返回「不适用」。",
        "- **脱敏红线**：模拟数据也写占位地名（街道 A–E），不写真地名/真值；"
        "来源统一标【模拟数据·待真实数据接入】。",
        "",
        "## 六、验证",
        "",
        "- 55 项全覆盖、四类互斥、状态与权威源交叉一致；断言前置写盘。",
        "- 不写入地方实测数值（脱敏红线：地方实操只标有无、不入库）。",
        "- 本表只登记现状、不造数；模拟数据到位后重跑本脚本可自动反映配置变化。",
    ]

    txt = "\n".join(lines) + "\n"
    assert "\r" not in txt
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        f.write(txt)
    print(f"写出 {OUT.name}：{len(rows)} 项 / {len(OUT.read_bytes())} 字节 / CRLF={OUT.read_bytes().count(bytes([13]))}")
    print("== 结论 == 全部断言通过 ✅")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
