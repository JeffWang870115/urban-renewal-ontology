# -*- coding: utf-8 -*-
r"""
回归基线·ABOX 纠错同步（2026-12-01 大王拍板「按 ABox 纠正」）
============================================================
把指标 19 / 22 的城区级 value 与街区级 unit_values 从 `mock补充-13项-v1.json` 动态同步到
`回归基线-样本市-v1.yaml`，替代 12-01 早版按大王手填 B/E 对调值锁定的断言。
街区全面积由 13 项数据生成器从 ABox 动态读取（B=7.19 / C=8.41 / E=10.95），本脚本不写死。

纪律：动态取数 + 反向断言 + 断言前置写盘 + 文本定点替换保注释 + CRLF=0。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
BASE = HERE / "回归基线-样本市-v1.yaml"
MOCK = HERE / "mock补充-13项-v1.json"
SEQ_UNITS = {19: ["NB_A", "NB_B", "NB_C", "NB_D", "NB_E", "URBAN"],
             22: ["NB_A", "NB_B", "NB_E", "URBAN"]}

failures: list[str] = []


def chk(cond: bool, msg: str) -> None:
    print(("  [OK] " if cond else "  [FAIL] ") + msg)
    if not cond:
        failures.append(msg)


def value_of(data: dict, seq: int, unit: str) -> float:
    hits = [r for r in data["block_lists"] if r["seq"] == seq and r["unit"] == unit]
    chk(len(hits) == 1, f"指标{seq} {unit} 覆盖率唯一（实测 {len(hits)}）")
    return float(hits[0]["coverage_pct"])


def block_span(text: str, seq: int) -> tuple[int, int]:
    m = re.search(rf"(?m)^  - seq: {seq}\s*$", text)
    chk(m is not None, f"基线命中指标{seq} 首个检查块")
    if m is None:
        return 0, 0
    nxt = re.search(r"(?m)^  - seq: \d+\s*$|^negative_tests:", text[m.end():])
    end = m.end() + nxt.start() if nxt else len(text)
    return m.start(), end


def rebuild(block: str, seq: int, data: dict) -> str:
    urban = value_of(data, seq, "URBAN")
    block = re.sub(r"(?m)^    value: .*$", f"    value: {urban:.10g}", block, count=1)
    block = re.sub(r"(?m)^    unit_values:\n(?:      .*\n?)*", "", block)
    lines = [
        "    # 12-01 大王拍板：街区面积按 ABox 纠正（B=7.19 / C=8.41 / E=10.95），手填对调值不得复活",
        "    unit_values:",
    ]
    for unit in SEQ_UNITS[seq]:
        lines.append(f"      - unit: {unit}\n        value: {value_of(data, seq, unit):.10g}")
    return block.rstrip("\n") + "\n" + "\n".join(lines) + "\n"


def main() -> int:
    data = json.loads(MOCK.read_text(encoding="utf-8"))
    raw = BASE.read_text(encoding="utf-8")
    old = yaml.safe_load(raw)
    # 同一 seq 可能有后续 grade_boundary 检查块，回读一律取首个（与改动目标一致）
    old_by_seq: dict[int, dict] = {}
    for c in old["checks"]:
        old_by_seq.setdefault(c["seq"], c)
    chk(all(s in old_by_seq for s in SEQ_UNITS), "基线已含 19/22 检查块（本脚本只改值不新增）")

    text = raw
    for seq in sorted(SEQ_UNITS, reverse=True):  # 从后往前替换，偏移量不失效
        start, end = block_span(text, seq)
        if not start and not end:
            continue
        text = text[:start] + rebuild(text[start:end], seq, data) + text[end:]

    # 反向断言：旧手填对调值锁定的断言不得残留
    for seq, stale in [(19, "55.5942"), (22, "35.1243"), (22, "6.0331")]:
        start, end = block_span(text, seq)
        chk(stale not in text[start:end], f"指标{seq} 旧断言 {stale} 已清除")
    chk(b"\r\n" not in text.encode("utf-8"), "CRLF=0")

    new = yaml.safe_load(text)
    by_seq: dict[int, dict] = {}
    for c in new["checks"]:
        by_seq.setdefault(c["seq"], c)
    for seq in SEQ_UNITS:
        chk(abs(float(by_seq[seq]["value"]) - value_of(data, seq, "URBAN")) < 1e-9,
            f"回读：指标{seq} 城区级基线值已同步")
        units = [u["unit"] for u in by_seq[seq].get("unit_values", [])]
        chk(units == SEQ_UNITS[seq], f"回读：指标{seq} 街区级单元锁定 {units}")
        chk(by_seq[seq]["grade"] == old_by_seq[seq]["grade"],
            f"指标{seq} 城区级落档未变（{by_seq[seq]['grade']}）")
    chk(len(new["checks"]) == len(old["checks"]), f"检查块总数不变（{len(new['checks'])}）")
    chk(not failures, f"前置断言全绿（失败 {len(failures)} 条）")
    if failures:
        return 1
    BASE.write_text(text, encoding="utf-8", newline="\n")
    print(f"== 结论 == 基线 19/22 已按 ABox 纠正同步 / 失败 {len(failures)} 条")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
