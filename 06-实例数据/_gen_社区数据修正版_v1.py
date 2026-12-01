# -*- coding: utf-8 -*-
"""
社区数据.xlsx 修正版生成器（2026-11-27 大王裁定）
- 口径：指标12 充电桩缺口 = Σ max(0, 小区需求 − 小区供给)（只累加正缺口）
- 修正：社区数据.xlsx Q列(17)/W列(23)「新能源汽车充电桩缺口数」按小区台账重算，
        文本格式沿用原件「数值,分别是X、Y、」；数值与名单同源同口径。
- 原件不动；另存 社区数据-修正版-20261127.xlsx（含真实地名，仅存 01-资料/，不入库）。
- 断言前置写盘；脱敏对照清单写 06-实例数据/（可公开）。
"""
from __future__ import annotations
import csv
import glob
import re
from collections import defaultdict
from pathlib import Path

from openpyxl import load_workbook
from rdflib import Graph, Namespace, RDF

ROOT = Path(__file__).resolve().parents[1]
UR = Namespace("https://ontology.cset-digital.cn/urban-renewal#")
ABOX = ROOT / "06-实例数据" / "abox" / "城市体检实例.ttl"
OUT_LIST = ROOT / "06-实例数据" / "指标12-修正对照-v1.csv"


def find_src(name: str) -> Path | None:
    """源码级脱敏：不硬编码真实地名目录，按文件名在 01-资料/ 下动态定位。"""
    hits = [p for p in glob.glob(str(ROOT / "01-资料" / "**" / name), recursive=True)
            if not Path(p).name.startswith("~$")]
    return Path(hits[0]) if hits else None


def lead_num(x):
    if x is None:
        return None
    m = re.match(r"\s*(-?\d+(?:\.\d+)?)", str(x).replace(",", ""))
    return float(m.group(1)) if m else None


def main() -> None:
    # 0) 动态定位源文件（源码零真实地名；原件/映射表缺失即拒跑）
    src = find_src("社区数据.xlsx")
    map_path = find_src("编号映射.csv")
    if src is None or map_path is None:
        raise FileNotFoundError("未找到社区数据.xlsx 或 编号映射.csv（01-资料 下动态查找）")
    dst = src.parent / "社区数据-修正版-20261127.xlsx"

    # 1) 小区台账正缺口（ABox 已脱敏，但映射表拿得到原名，仅本地使用）
    g = Graph().parse(str(ABOX), format="turtle")
    orig = {}
    with open(map_path, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            orig[row["编号"]] = row["原名（本地，不入库）"]
    pos_sum: dict[str, float] = defaultdict(float)
    pos_names: dict[str, list[str]] = defaultdict(list)
    signed_sum: dict[str, float] = defaultdict(float)
    for rq in g.subjects(RDF.type, UR.ResidentialQuarter):
        cm = g.value(rq, UR.locatedIn)
        if cm is None:
            continue
        code = str(cm).split("#")[-1]
        d = g.value(rq, UR.evChargerDemand)
        s = g.value(rq, UR.evChargerSupply)
        if d is None or s is None:
            continue
        diff = float(d) - float(s)
        signed_sum[code] += diff
        if diff > 0:
            pos_sum[code] += diff
            rqcode = str(rq).split("#")[-1]
            name = orig.get(rqcode, "").split("/")[-1]
            if name:
                pos_names[code].append(name)

    # 2) 断言前置写盘
    checks: list[tuple[bool, str]] = []
    checks.append((abs(sum(pos_sum.values()) - 7037.0) < 1e-6,
                   f"台账正缺口合计 7037（实测 {sum(pos_sum.values()):g}）"))
    checks.append((abs(sum(signed_sum.values()) - 6868.0) < 1e-6,
                   f"台账带符号合计 6868（实测 {sum(signed_sum.values()):g}）"))
    checks.append((len(pos_sum) > 0, f"有正缺口社区 {len(pos_sum)} 个"))
    checks.append((all(v >= 0 for v in pos_sum.values()), "正缺口非负"))
    bad = [m for m, ok in checks if not ok]
    if bad:
        raise AssertionError("断言未过，拒绝写盘：" + " / ".join(bad))

    # 3) 复制原件→修正版，只改 Q(17)/W(23)
    wb = load_workbook(src)
    ws = wb.worksheets[0]
    code_by_row: dict[int, str] = {}
    cur_street = ""
    for r in range(4, ws.max_row + 1):
        st = ws.cell(r, 1).value
        cmn = ws.cell(r, 2).value
        if st and str(st).strip():
            cur_street = str(st).strip()
        if not cmn:
            continue
        key = cur_street + "/" + str(cmn).strip()
        code = next((c for c, nm in orig.items() if c.startswith("CM_") and nm == key), None)
        if code is None:
            raise AssertionError(f"第{r}行社区未匹配编号：{key}")
        code_by_row[r] = code

    changes = []
    for r, code in sorted(code_by_row.items()):
        before_q = ws.cell(r, 17).value
        before_w = ws.cell(r, 23).value
        v = pos_sum.get(code, 0.0)
        names = sorted(pos_names.get(code, []))
        txt = (f"{v:.2f}" + (",分别是" + "、".join(names) + "、" if names else ""))
        ws.cell(r, 17).value = txt
        ws.cell(r, 23).value = txt
        oldv = lead_num(before_w)
        if oldv is None or abs(oldv - v) >= 0.005 or str(before_q) != str(before_w):
            changes.append((code, oldv, v, float(signed_sum.get(code, 0.0)), before_w, txt))

    # 4) 修正版写盘（原件不动）
    wb.save(dst)

    # 5) 回读校验：Q=W、数值=台账正缺口、合计7037
    wb2 = load_workbook(dst, data_only=True)
    ws2 = wb2.worksheets[0]
    total = 0.0
    for r, code in code_by_row.items():
        q = ws2.cell(r, 17).value
        w = ws2.cell(r, 23).value
        assert q == w, f"第{r}行 Q≠W"
        n = lead_num(w)
        assert n is not None and abs(n - pos_sum.get(code, 0.0)) < 0.005, f"第{r}行数值不符"
        total += n
    assert abs(total - 7037.0) < 1e-6, f"修正版合计 {total} ≠ 7037"
    assert src.stat().st_size > 0 and dst.exists(), "原件/修正版文件异常"

    # 6) 脱敏对照清单（公开区，只写脱敏编号+数值，不写真实地名）
    with open(OUT_LIST, "w", encoding="utf-8", newline="\n") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["社区编号", "修正前填报值", "修正后正缺口值", "台账带符号值",
                    "差值(后-前)", "是否变更", "说明"])
        for code, oldv, newv, signed, before, after in changes:
            d = "" if oldv is None else round(newv - oldv, 2)
            w.writerow([code, "" if oldv is None else f"{oldv:g}", f"{newv:g}",
                        f"{signed:g}", d, "是",
                        "只累加正缺口；以小区台账为准改社区表（2026-11-27 大王裁定）"])
        # 全部社区对照（含未变更者，便于审计）
        for r, code in sorted(code_by_row.items()):
            if any(c[0] == code for c in changes):
                continue
            v = pos_sum.get(code, 0.0)
            w.writerow([code, f"{v:g}", f"{v:g}", f"{signed_sum.get(code, 0.0):g}",
                        "0", "否", "与台账一致，未改"])

    print(f"修正版：{dst.name}")
    print(f"社区 {len(code_by_row)} / 变更 {len(changes)} / 正缺口Σ {sum(pos_sum.values()):g} / 带符号Σ {sum(signed_sum.values()):g}")
    print(f"对照清单：{OUT_LIST.name}")
    print("断言全绿")


if __name__ == "__main__":
    main()
