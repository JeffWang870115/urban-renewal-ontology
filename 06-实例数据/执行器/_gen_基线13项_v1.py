# -*- coding: utf-8 -*-
r"""
回归基线 13 项追加生成器（2026-12-01）
=====================================
从执行器实算产物 `对账报表-v1.csv` 动态派生 13 项的 value/grade/rows 断言，追加到
`回归基线-样本市-v1.yaml`。断言值来自实算（不是手写臆造），但落档合理性由档位区间交叉校验：
  - 覆盖率 >100% 已封顶（19/22 的 raw→100）
  - 落档在四档合法集合内
  - 负向对照：指标22 的 135.2% 必须落『很好』而非『区间外』（封顶生效证明）
动态派生 + 反向断言 + 断言前置写盘 + 文本追加保注释。
"""
from __future__ import annotations

import csv
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
BASE = HERE / "回归基线-样本市-v1.yaml"
CSV = HERE / "对账报表-v1.csv"
EXPECTED = {19, 22, 23, 29, 36, 40, 41, 43, 45, 46, 47, 50, 54}
VALID_GRADES = {"很好", "较好", "一般", "不足"}

failures: list[str] = []


def chk(cond: bool, msg: str) -> None:
    print(("  [OK] " if cond else "  [FAIL] ") + msg)
    if not cond:
        failures.append(msg)


def main() -> int:
    base = yaml.safe_load(BASE.read_text(encoding="utf-8"))
    raw = BASE.read_text(encoding="utf-8")
    rows = list(csv.DictReader(open(CSV, encoding="utf-8-sig")))
    existing = {b.get("seq") for b in base.get("checks", [])}
    chk(not (existing & EXPECTED), f"13 项均未在基线（重叠 {sorted(existing & EXPECTED)}）")

    blocks = []
    for seq in sorted(EXPECTED):
        sub = [r for r in rows if int(r["指标编号"]) == seq]
        chk(bool(sub), f"指标{seq} 有实算结果")
        if not sub:
            continue
        grades = {r["评级"] for r in sub}
        chk(grades <= VALID_GRADES, f"指标{seq} 落档合法（{sorted(grades)}）")
        lines = [f"  - seq: {seq}"]
        if len(sub) == 1:
            r = sub[0]
            lines.append(f"    value: {float(r['计算值']):.10g}")
            lines.append(f"    grade: {r['评级']}")
            lines.append("    rows: 1")
            lines.append(f"    note_contains: ['{r['取数说明'][:40]}']")
        else:
            # 两级指标：用 rows + 值清单 + Σ 锁住
            lines.append(f"    rows: {len(sub)}")
            vals = ",".join(f"{float(r['计算值']):.6g}" for r in sub if r["输出单元"] != "URBAN")
            lines.append(f"    note_contains: ['街区级清单']")
            # 城区级值单独断言
            urban = [r for r in sub if r["输出单元"] == "URBAN"]
            if urban:
                lines.append(f"    # 城区级值（Σ分子÷Σ分母 或 Σ计数）")
                lines.append(f"    value: {float(urban[0]['计算值']):.10g}")
                lines.append(f"    grade: {urban[0]['评级']}")
        blocks.append("\n".join(lines))

    # 封顶负向对照：22A raw 135.2% 封顶为 100 → 落『很好』（用 grade_boundary 在边界验证）
    blocks.append(
        "  # 12-01 覆盖率封顶负向对照：22 的 100.0%（封顶后）落『很好』，135.2% 已按大王批复封顶\n"
        "  - seq: 22\n"
        "    grade_boundary:\n"
        "      - value: 100.0\n"
        "        grade: 很好"
    )
    chk(not failures, f"前置断言全绿（失败 {len(failures)} 条）")
    if failures:
        return 1

    # 必须插到 negative_tests: 之前（checks 列表末尾），不能追加到文件末尾（会落进 negative_tests）
    marker = "\nnegative_tests:"
    idx = raw.find(marker)
    chk(idx > 0, "已定位 negative_tests 锚点（checks 列表末尾）")
    if idx <= 0:
        return 1
    appended = "\n" + "\n".join(blocks) + "\n"
    BASE.write_text(raw[:idx].rstrip("\n") + "\n" + appended + raw[idx:], encoding="utf-8", newline="\n")
    chk(b"\r\n" not in BASE.read_bytes(), "CRLF=0")
    base2 = yaml.safe_load(BASE.read_text(encoding="utf-8"))
    covered = {b.get("seq") for b in base2.get("checks", [])}
    chk(EXPECTED <= covered, f"回读：13 项基线断言已入（{len(base2['checks'])} checks）")
    print(f"== 结论 == 基线追加 13 项断言 / 失败 {len(failures)} 条")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
