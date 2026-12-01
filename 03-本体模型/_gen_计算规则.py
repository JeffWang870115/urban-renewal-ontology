# -*- coding: utf-8 -*-
"""
W-B08 计算规则 TTL 生成器（2026-11-23 建，2026-11-26 合入前 26 项）
=====================================================================
定位：回答「指标值怎么算」——把 2026 版 **55 项指标**的计算规则结构化：
分子 / 分母 / 计算式 / 统计范围 / 时间基准 / 量纲 / 判定范式 / 依据 / 共性因子。

合入决议（2026-11-26 大王拍板，承 11-23 决策 10）：
  - 计算规则 TTL **保持一份**，前 26 项（住房/小区/社区/街区）与城区 29 项
    （27–55）合入同一文件；不再分建。
  - 算法大类（calcForm）沿用城区六形态 R1–R6：
    · 19 / 22 空间覆盖率 → R1（与城区 27 / 48 完全同构，同用建成区总居住用地面积）
    · 12    充电桩缺口   → R3（源文档映射「R3＝求和/缺口」；另注明「供需缺口求和、
                          非年度差分」，避免 R3 形态名「差值/增量」被引申误读）
    · 其余 23 项         → R4（count(实体,条件) 或 Σ长度；含 A2 多核查项 OR、
                          B 三档判定前置两种复合计数，细类字段负责区分）
  - 判定细类（calcParadigm）**复用现成字段**，不新增属性：细类全集动态解析
    《判定范式归纳-v1.md》§三（55 项归属明细）；据此同步纠正城区 37（旧 D→R6）、
    39（旧 D→R5）两条过时值（2026-11-09 已析出，TTL 当时未同步）。
  - 指标 14 的三档阈值矩阵【待核】**不写入**本 TTL（留指标 14 样板任务）。

T 系列剔除（2026-11-09 批注⑤ / Q14=③ / 2026-11-23 大王再次明确）：
  T5–T14 系自治区**特色指标**，不属部委规定的 55 项指标，研究任务一律剔除。
  源文档 `城区指标计算规则与共性因子-v1.md` §四保留 39 条原貌（研究资料不改写），
  本生成器读入后**只保留数字编号**，TTL 中不产生任何 Indicator_T* 主体。

2026-11-26 批注裁定（覆盖决策 10 的「原样保留、不选边」）：
  大王在《计算规则TTL合入审阅稿》逐条批注 17 条，明确对冲突选边、补分式、改范围。
  **后令覆盖前令**：以 REVIEW_OVERRIDES 定点覆盖字段；源文档原貌不动（研究资料），
  历史裁定留痕在批注版审阅稿 `_bak_20261126_merge/审阅稿-大王批注版.md`。
  · 统计范围：32/33/34/36/44/45 统一建成区；35 保留「核心保护范围」（大王当场改判），
    34/35 时间基准落实「当前年度」。
  · 冲突选边：47 分母取计划改造长度；51 分母取全部分部分项工程数；
    43 补「÷建成区面积」的分式（大王给出，非老奴臆造）；42 按手册原式不纠结。
  · 公式修正：28 改差值式（本年度总面积−上年度总面积）；44 改建成区应急供水口径。
  · 适用性：38 仅轨道城市（确认）；45 去「仅超大特大城市」限定。
  · 调查统计型 46/49/55 确认无分式；37 按「哪个简单按哪个来」取普通平均。

硬纪律：
  1. 计算与评价分建——本 TTL **不含四档评级词**（很好/较好/一般/不足）。
     「未配建 / 配建不达标 / 达标」是社区指标算出指标值的**前置判定**
     （判每社区是否计入分子，属「怎么算」），**允许**作为计算条件出现。
  2. 不臆造、原样标准——原 6 处冲突底稿保留在 CAVEATS（历史留痕，不再落盘）；
     11-26 批注裁定后按 REVIEW_20261126 定点覆盖，所有补入的分式/选边**来源均为大王批注**，
     非老奴臆造；手册未列分式的计数型公式字段仍留空；未获批注的 52 原【待核】保留。
  3. 2026-12-01 大王拍板 B 案（总纲 §9.2）：CalculationRule 类与 18 个计算规则层
     属性已正式入主 TBox（定义域单类 CalculationRule，规避 2026-11-08 类型爆炸
     教训①）。本 TTL 仍以 Indicator_N 为主体，另声明 rdf:type ur:CalculationRule，
     与已有 rdf:type ur:Indicator 并存（一体两型设计约定）；执行器按 URI 取数不变。
     Q18「计算与评价分建 TTL」格局不变；本 TTL 仍不新建 owl:Class。

数据来源（唯一数据源，脚本动态解析，反向断言防漂移）：
  - 04-指标映射/城区指标计算规则与共性因子-v1.md §四（39 条逐条表）+ §六（7 处冲突）
  - 04-指标映射/指标公式展开表-v1.md §一（29 + 26 项的范式/范围/时间/来源/依据）
  - 04-指标映射/判定范式归纳-v1.md §三（55 项细类归属，动态解析）
  - 04-指标映射/55项指标.yaml（编号、公式原文、单位，零拼接）

纪律：Path(__file__)、断言前置写盘、负向测试、CRLF=0、脱敏无真名/无绝对路径。
"""
from __future__ import annotations

import re
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, RDFS, OWL, XSD

HERE = Path(__file__).resolve().parent
PROJ = HERE.parent
CALC_MD = PROJ / "04-指标映射/城区指标计算规则与共性因子-v1.md"
FORMULA_MD = PROJ / "04-指标映射/指标公式展开表-v1.md"
PARADIGM_MD = PROJ / "04-指标映射/判定范式归纳-v1.md"
YAML = PROJ / "04-指标映射/55项指标.yaml"
OUT = HERE / "城市体检-更新计算规则.ttl"

NS = "https://ontology.cset-digital.cn/urban-renewal#"
UR = Namespace(NS)

# 计算规则层属性（2026-12-01 B 案：18 项已正式入主 TBox，domain=CalculationRule）
PROPS: dict[str, tuple[str, str]] = {
    # URI 名: (中文标签, rdf 类型)
    "calcForm":        ("计算形态（R1–R6）", "DatatypeProperty"),
    "calcParadigm":    ("判定范式（细类）", "DatatypeProperty"),
    "numeratorExpr":   ("分子／被计数项", "DatatypeProperty"),
    "denominatorExpr": ("分母／基准量", "DatatypeProperty"),
    "formulaExpr":     ("计算式原文", "DatatypeProperty"),
    "calcScope":       ("统计范围／计算单元", "DatatypeProperty"),
    "timeBasis":       ("时间基准", "DatatypeProperty"),
    "dataSourceNote":  ("数据来源说明", "DatatypeProperty"),
    "dimensionUnit":   ("计量单位／量纲", "DatatypeProperty"),
    "commonFactor":    ("共性因子（F1–F9）", "DatatypeProperty"),
    "requiresGIS":     ("是否需 GIS 空间计算", "DatatypeProperty"),
    "applicability":   ("适用性限定", "DatatypeProperty"),
    "caliberCaveat":   ("口径冲突／待核（原样保留）", "DatatypeProperty"),
    "calcBasisText":   ("依据／阈值原文", "DatatypeProperty"),
    "sourceRef":       ("来源文件与表号", "DatatypeProperty"),
    "calcStatus":      ("状态标注", "DatatypeProperty"),
    # 11 号指标前置判定专用；原覆盖层直写、连 rdf:type 都无，B 案一并补正
    "judgeThreshold":  ("前置判定阈值", "DatatypeProperty"),
    "judgeExpr":       ("前置判定表达式", "DatatypeProperty"),
}

# 口径冲突（源文档 §六）；编号 -> 原文并置说明。38/45 为适用范围特例。
# 冲突5（T7）随 T 系列剔除，不在本 TTL 落盘（源文档 §六保留原文）。
CAVEATS: dict[str, list[str]] = {
    "32": ["【待核·冲突1】统计范围自相矛盾：手册【体检内容】=建成区、【测算方法】=城市辖区；本 TTL 两值并存不选边（11-09 曾裁定统一建成区，11-23 决策10要求原样保留）"],
    "33": ["【待核·冲突1】统计范围自相矛盾：手册【体检内容】=建成区、【测算方法】=城市辖区；本 TTL 两值并存不选边（11-09 曾裁定统一建成区，11-23 决策10要求原样保留）"],
    "47": ["【待核·冲突2】分母两说：①改造计划长度（手册主口径）②排查发现总长度（报告说明）；本 TTL 两值并存不选边"],
    "43": ["【待核·冲突3】量纲不匹配：手册公式仅给每小时抽排水量、单位却为 m³/h/km²（缺 ÷建成区面积）；本 TTL 不臆造分式"],
    "42": ["【待核·冲突4】分母量纲存疑：死亡率=死亡人数÷在建项目数，% 维度不严格；本 TTL 原样保留不修正"],
    "38": ["【待核·冲突6】适用性限定：仅轨道建设的城市计算；无轨道城市无需计算"],
    "45": ["【待核·冲突6】适用性限定：仅超大特大城市", "【待核·冲突7】手册未列分式，属调查统计即得，公式字段留空不臆造"],
    "34": ["【待核·冲突7】手册未列分式，属调查统计即得，公式字段留空不臆造"],
    "35": ["【待核·冲突7】手册未列分式，属调查统计即得，公式字段留空不臆造"],
    "46": ["【待核·冲突7】手册未列分式，属调查统计即得，公式字段留空不臆造"],
    "49": ["【待核·冲突7】手册未列分式，属调查统计即得，公式字段留空不臆造"],
    "55": ["【待核·冲突7】手册未列分式，属调查统计即得，公式字段留空不臆造"],
}
NO_FORMULA = {"34", "35", "45", "46", "49", "55"}   # 手册未列分式，不得臆造
FORMULA_CONFLICT = {"42"}                           # 42 手册未列分式 + 量纲不纠结，公式留空
# 43 / 47 原在同集，11-26 批注分别给出「÷建成区面积」「分母取计划改造长度」，已移出。

# 2026-11-26 大王在审阅稿逐条批注的定点覆盖（后令覆盖决策 10「原样保留、不选边」）。
# 结构：编号 -> {TTL 属性名: 值}；值为 None 表示**不写该属性**（用于删适用性限定）。
# 所有补入的分式/选边均出自大王批注原文，非老奴臆造；源文档 39 条原貌不动。
REVIEW_20261126: dict[str, dict[str, object]] = {
    "28": {  # 批注：新增面积＝本年度总面积−上年度总面积（D 项表述差异消项）
        "formulaExpr": "本年度体育场地总面积 − 上一年度体育场地总面积",
        "caliberCaveat": ["【11-26批注裁定】新增面积＝本年度总面积−上年度总面积；D项表述差异消项（原YAML求和口径停用）"],
    },
    "32": {  # 批注：确认为建成区（冲突1 消项）
        "calcScope": ["建成区"],
        "caliberCaveat": ["【11-26批注裁定】统计范围确认为建成区；冲突1消项（源文档两口径原貌保留）"],
    },
    "33": {
        "calcScope": ["建成区"],
        "caliberCaveat": ["【11-26批注裁定】统计范围确认为建成区；冲突1消项（源文档两口径原貌保留）"],
    },
    "34": {  # 批注：确认为建成区、体检时段即当前年度
        "calcScope": ["建成区"],
        "timeBasis": "当前年度",
        "caliberCaveat": ["【11-26批注确认】调查统计即得、无分式；范围建成区、体检时段为当前年度"],
    },
    "35": {  # 批注字面「确认为建成区」，大王当场改判：保留核心保护范围，只落实当前年度
        "timeBasis": "当前年度",
        "caliberCaveat": ["【11-26批注确认】保留核心保护范围（大王当场改判）、体检时段为当前年度；调查统计无分式"],
    },
    "36": {  # 批注：统计范围统一改成建成区
        "calcScope": ["建成区"],
        "caliberCaveat": ["【11-26批注裁定】统计范围统一为建成区"],
    },
    "37": {  # 批注：两来源口径不一致，哪个简单按哪个来 → 取普通平均（avg），D 项消项
        "numeratorExpr": "机动车高峰期行驶速度观测值",
        "denominatorExpr": None,  # 普通平均无「车道公里权重」分母，删（加权口径停用）
        "caliberCaveat": ["【11-26批注裁定】手册正文与附件一体检内容口径不一致，取简单口径（普通平均，avg）、无加权分母；大类 R6 标签沿用源文档。D项表述差异消项"],
    },
    "38": {  # 批注：仅轨道城市计算，无轨道城市无需计算
        "caliberCaveat": ["【11-26批注确认】仅轨道建设的城市计算，无轨道城市无需计算"],
    },
    "42": {  # 批注：按手册计算规则定，不纠结量纲
        "dimensionUnit": "%",
        "caliberCaveat": ["【11-26批注裁定】按手册计算规则计算、量纲不纠结；手册未列分式，公式字段留空"],
    },
    "43": {  # 批注：按手册定义统计抽排水量，然后除以建成区面积（冲突3 消项）
        "numeratorExpr": "排水防涝抽水泵、移动泵车及配套自主发电等应急设施每小时抽排水量",
        "denominatorExpr": ["建成区面积"],
        "formulaExpr": "应急设施每小时抽排水量 ÷ 建成区面积",
        "caliberCaveat": ["【11-26批注裁定】按手册定义补『÷建成区面积』；冲突3消项"],
    },
    "44": {  # 批注：建成区应急供水量＋备用水源能力 ÷ 日常总供水能力（D 项消项）
        "numeratorExpr": "建成区应急供水量＋备用水源能力",
        "formulaExpr": "建成区应急供水量＋备用水源能力 ÷ 日常总供水能力 × 100%",
        "caliberCaveat": ["【11-26批注裁定】按建成区应急供水量＋备用水源能力÷日常总供水能力计算；D项表述差异消项"],
    },
    "45": {  # 批注：统计设施个数即可、不限超大特大城市；问答确认范围改建成区
        "calcScope": ["建成区"],
        "applicability": None,
        "caliberCaveat": ["【11-26批注裁定】仅统计具备条件的设施个数、不限城市规模；范围建成区、调查统计无分式"],
    },
    "46": {"caliberCaveat": ["【11-26批注确认】调查统计即得、无分式"]},
    "47": {  # 批注：分母取计划改造长度（冲突2 消项）
        "denominatorExpr": ["改造计划长度"],
        "formulaExpr": "年度更新改造长度 ÷ 改造计划长度 × 100%",
        "caliberCaveat": ["【11-26批注裁定】分母取改造计划长度；冲突2消项"],
    },
    "49": {"caliberCaveat": ["【11-26批注确认】调查统计即得、无分式"]},
    "51": {  # 批注：分母取全部分部分项工程数（D 项消项）
        "denominatorExpr": ["全部分部分项工程数"],
        "formulaExpr": "纳入监测网络的危大工程数 ÷ 全部分部分项工程数 × 100%",
        "caliberCaveat": ["【11-26批注裁定】分母取全部分部分项工程数、分子沿用手册原文；D项表述差异消项"],
    },
    "55": {"caliberCaveat": ["【11-26批注确认】调查统计即得、无分式"]},
}

# 2026-11-27 大王定稿：指标 11「停车泊位存在较大缺口的小区数（个）」三步计算口径。
# 后令覆盖前令：整体替代手册原文「<1车位/户 或 统筹周边仍不足」（大王 11-27 拍板整体替代）。
# 三步口径：① 缺口数=车位总需求数(小区户数)−车位现状数；② 比例=缺口数÷需求数×100%；
#          ③ 比例≥25% → 该小区「存在较大缺口」，指标值=满足条件的小区数。
# 需求数取小区基本信息 housingUnitCount（大王定：先取小区，无则取下辖楼栋）；25% 属计算前置判定阈值，非评价档位。
# 源文档 55项指标.yaml / 指标公式展开表-v1.md 原貌不动；仅本覆盖层定点改写。
# 2026-12-01 大王定稿（架构纠正）：分母概念与数值分离。
# 概念统一为主TTL ur:PermanentPopulation（建成区常住人口），计算规则只引用概念名、不写死数值；
# 具体值 640500 在 ABox 城区实例 UD_01.residentPopulation 维护（2025 统计公报 64.05 万，
# 大王统一口径按此值作建成区常住人口基数）。45/46 每万人换算同此口径。
# 先前版本曾把「全市常住人口640500人」硬编码进 denominatorExpr，违反语义层/实例层分离，已撤销。
REVIEW_20261201: dict[str, dict[str, object]] = {
    "29": {
        "denominatorExpr": "建成区常住人口（概念：主TTL ur:PermanentPopulation；具体值见 ABox UD_01.residentPopulation）",
        "caliberCaveat": ["【12-01大王定稿·架构纠正】分母概念=建成区常住人口（主TTL PermanentPopulation），值=640500 在 ABox UD_01.residentPopulation 维护；计算规则不写死数值；撤销旧版硬编码『全市常住人口640500人』"],
    },
}

REVIEW_20261127: dict[str, dict[str, object]] = {
    "11": {
        "formulaExpr": "三步：①车位缺口数=小区车位总需求数(=小区户数)−小区车位现状数；②缺口比例=缺口数÷需求数×100%；③比例≥25%判为该小区『存在较大缺口』；指标值=满足小区数",
        "numeratorExpr": "小区（车位缺口比例≥25%）",
        "denominatorExpr": ["小区车位总需求数(=小区户数，取housingUnitCount)"],
        "calcScope": ["居住小区"],
        "judgeThreshold": ["25%"],
        "judgeExpr": ["车位缺口比例 = (小区户数 − 小区车位现状数) ÷ 小区户数 × 100%"],
        "caliberCaveat": ["【11-27大王定稿】整体替代手册原文『<1车位/户或统筹周边仍不足』；三步判定阈值25%；需求数取小区户数(先小区基本信息housingUnitCount，无则取下辖楼栋)",
                          "【11-27数据缺口】57小区户数=0且人口=0、楼栋仅单元数无户数，无法算比例，排除不计"],
    },
    "12": {
        # 2026-11-27 大王二裁定：只累加正缺口 max(0,需求−供给)，供给富余不回冲。
        # 源文档 55项指标.yaml 第185行公式原貌不动；本覆盖层定点改写公式与口径说明。
        "formulaExpr": "Σ max(0, 居民需求 − 供给)，即只累加正缺口（供给富余不回冲）",
        "numeratorExpr": "各小区 max(0, 充电桩居民需求 − 现有供给)",
        "caliberCaveat": ["【口径说明】本条为供需缺口求和（Σ max(0,居民需求−供给)），非年度差分；R3 形态名『差值／增量』在本条作广义理解（源文档映射 R3＝求和/缺口）",
                          "【11-27大王二裁定】只累加正缺口：供给富余的小区记0、不回冲他小区缺口；带符号Σ6868→正缺口Σ7037，社区表 Q/W 列已按台账另存修正版"],
    },
}

# 前 26 项合入定案（2026-11-26 大王同意）：算法大类只有三个例外，其余全归 R4。
LOCAL_FORM_EXCEPTION = {"12": "R3", "19": "R1", "22": "R1"}
LOCAL_FORM_DEFAULT = "R4"
LOCAL_12_NOTE = "【口径说明】本条为供需缺口求和（Σ居民需求−供给），非年度差分；R3 形态名『差值／增量』在本条作广义理解（源文档映射 R3＝求和/缺口）。"

# 术语隔离：本 TTL 严禁出现「评价四档评级」（落哪档，归评价规则 TTL）。
# 三档配建分类是社区指标的计算前置判定（判该社区是否计入指标值），不是评价等级，
# 不在此禁列——决策 10 原始约束禁止的是「评价规则 TTL 混入三档」，非本 TTL。
BANNED_TERMS = ["很好", "较好", "一般", "不足"]


def clean(cell: str) -> str:
    """去 markdown 加粗/换行符，保留【待核】等口径标注原文。"""
    return cell.replace("**", "").replace("<br>", " / ").strip()


def parse_calc_table() -> list[list[str]]:
    """动态解析 城区指标计算规则与共性因子-v1.md §四 39 条逐条表。"""
    rows: list[list[str]] = []
    in_table = False
    for ln in CALC_MD.read_text(encoding="utf-8").splitlines():
        if ln.startswith("| 编号") and "形态" in ln:
            in_table = True
            continue
        if not in_table or not ln.startswith("|"):
            if rows and in_table and not ln.startswith("|"):
                break
            continue
        cells = [clean(c) for c in ln.strip().strip("|").split("|")]
        if len(cells) < 7 or not re.fullmatch(r"(?:T\d+|\d+)", cells[0]):
            continue
        rows.append(cells[:7])  # 编号,指标,形态,分子,分母,计算单元,单位
    return rows


def parse_formula_table() -> dict[str, dict[str, str]]:
    """动态解析 指标公式展开表-v1.md §一 两批表：范式/范围/时间/来源/依据。"""
    out: dict[str, dict[str, str]] = {}
    for ln in FORMULA_MD.read_text(encoding="utf-8").splitlines():
        if not ln.startswith("|"):
            continue
        cells = [clean(c) for c in ln.strip().strip("|").split("|")]
        if len(cells) < 9 or not re.fullmatch(r"\d+", cells[0]):
            continue
        seq = cells[0]
        if seq in out:  # 同一编号只取首见（表头行已由正则滤掉）
            continue
        out[seq] = {
            "paradigm": cells[2], "num": cells[3], "den": cells[4],
            "scope": cells[5], "time": cells[6],
            "source": cells[7], "basis": cells[8],
        }
    return out


def _expand_seqs(chunk: str) -> set[str]:
    """从『13 · 16 · 1–8（住房，32 子项）』解析出编号全集。"""
    out: set[str] = set()
    for m in re.finditer(r"(\d+)\s*[–-]\s*(\d+)", chunk):
        out.update(str(i) for i in range(int(m.group(1)), int(m.group(2)) + 1))
    for m in re.finditer(r"\d+", re.sub(r"\d+\s*[–-]\s*\d+", "", chunk)):
        out.add(m.group(0))
    return out


def parse_paradigm_index() -> dict[str, str]:
    """动态解析 判定范式归纳-v1.md §三：编号 -> 判定范式细类（55 项权威映射）。

    不写死清单——细类全集来自权威文档；曾因写死清单吞掉 7 类声明（见项目记忆）。
    """
    txt = PARADIGM_MD.read_text(encoding="utf-8")
    part = txt.split("## 三、55 项归属明细")[1].split("## 四、")[0]
    out: dict[str, str] = {}
    for ln in part.splitlines():
        if not ln.startswith("|"):
            continue
        cells = [clean(c) for c in ln.strip().strip("|").split("|")]
        if len(cells) < 2:
            continue
        head, body = cells[0], cells[1]
        # C 行含两个子类：**C1**：19·22·27·48 / **C2**：31·32…
        if "C1" in body or "C2" in body:
            for sub, chunk in re.findall(r"(C1|C2)：([^/]+)", body):
                for s in _expand_seqs(chunk):
                    out[s] = sub
            continue
        m = re.match(r"(A1|A2|B|C|D|R5|R6|E)\b", head)
        if not m:
            continue
        para = m.group(1)
        # B2 二值判定（11 停车缺口）单列，正文写「｜B2：11」
        if "B2" in body:
            for s in _expand_seqs(body.split("B2：")[1]):
                out[s] = "B2"
            body = body.split("｜")[0]
        for s in _expand_seqs(body):
            out[s] = para
    return out


def yaml_index() -> dict[str, dict[str, str]]:
    """解析 55项指标.yaml：seq -> {name, formula, unit}（公式原文，零拼接）。"""
    txt = YAML.read_text(encoding="utf-8")
    out: dict[str, dict[str, str]] = {}
    for m in re.finditer(r"- seq: (\d+)\s*\n\s*code:[^\n]*\n\s*name: \"([^\"]+)\"", txt):
        seq = m.group(1)
        block = txt[m.start():m.start() + 900]
        fm = re.search(r"\n\s*formula: \"([^\"]*)\"", block)
        um = re.search(r"\n\s*unit: \"([^\"]*)\"", block)
        out[seq] = {"name": m.group(2), "formula": fm.group(1) if fm else "",
                    "unit": um.group(1) if um else ""}
    return out


def build() -> tuple[Graph, int]:
    src_rows = parse_calc_table()
    # T 系列剔除：源文档 39 条原貌只读，落盘只保留数字编号 27–55（29 条）
    city_rows = [r for r in src_rows if r[0].isdigit()]
    formula = parse_formula_table()
    para_idx = parse_paradigm_index()
    yidx = yaml_index()
    seqs = set(yidx)

    # ---- 断言前置（写盘前全部通过）----
    assert len(src_rows) == 39, f"源文档 §四应为 39 条，实际 {len(src_rows)}"
    city_ids = [r[0] for r in city_rows]
    assert len(city_ids) == 29 and len(set(city_ids)) == 29, f"城区应 29 条唯一编号，实际 {len(city_ids)}"
    basic = {s for s in city_ids if s.isdigit()}
    tseries_src = {s for s in (r[0] for r in src_rows) if s.startswith("T")}
    assert basic == {str(i) for i in range(27, 56)}, f"城区基础指标非 27-55：{sorted(basic)}"
    assert tseries_src == {f"T{i}" for i in range(5, 15)}, f"源 T 系列非 T5-T14：{sorted(tseries_src)}"
    assert not any(s.startswith("T") for s in city_ids), "T 系列未剔净"
    # 55 项全覆盖：编号全集 = 1–55，三份源逐项对齐
    assert set(para_idx) == {str(i) for i in range(1, 56)}, f"判定范式归属非 1-55：{sorted(set(para_idx) ^ {str(i) for i in range(1,56)})}"
    assert set(formula) == {str(i) for i in range(1, 56)}, "公式展开表非 1-55 全覆盖"
    assert seqs == {str(i) for i in range(1, 56)}, "YAML 非 1-55 全覆盖"
    assert all(yidx[s]["formula"] for s in yidx), "YAML 有指标缺公式原文"
    assert all(c in city_ids for c in CAVEATS), "冲突编号有不在城区 29 条内者"
    for seq in basic:
        assert seq in formula, f"城区指标 {seq} 在公式展开表 §一 缺行"
    # 定案断言：前 26 三项例外 + 其余 23 默认 R4
    local_ids = {str(i) for i in range(1, 27)}
    assert set(LOCAL_FORM_EXCEPTION) <= local_ids, "前26项形态例外编号越界"
    assert len(local_ids) - len(LOCAL_FORM_EXCEPTION) == 23, "前26项默认 R4 条数非 23"
    # 细类实证：37/39 必须已析出入 R6/R5（防源文档升版后静默回退）
    assert para_idx["37"] == "R6" and para_idx["39"] == "R5", "37/39 细类未按 11-09 析出为 R6/R5"

    g = Graph()
    g.bind("ur", UR)
    g.bind("owl", OWL)
    g.bind("rdfs", RDFS)
    g.bind("xsd", XSD)

    # 计算规则层属性声明（无 domain/range，避免 rdfs 推理类型爆炸）
    for name, (label, typ) in PROPS.items():
        p = UR[name]
        g.add((p, RDF.type, getattr(OWL, typ)))
        g.add((p, RDFS.label, Literal(label, lang="zh")))

    def emit(seq: str, form: str, num: str, den: str, scope: str, t_basis: str,
             src: str, unit: str, basis: str, yform: str, caveat: list[str],
             *, local: bool, src_ref: str, calc_status: str) -> None:
        ind = UR[f"Indicator_{seq}"]
        # B 案：主体同时是 Indicator 与 CalculationRule（一体两型），不新增 URI
        g.add((ind, RDF.type, UR.CalculationRule))
        f = formula.get(seq, {})
        para = para_idx.get(seq) or f.get("paradigm") or "【待核·源未列范式】"
        # 覆盖层合并：11-26 批注 + 11-27 大王定稿 + 12-01 定稿（后者后令覆盖前者）
        ov = {**REVIEW_20261126.get(seq, {}), **REVIEW_20261127.get(seq, {}),
              **REVIEW_20261201.get(seq, {})}

        if seq in ("32", "33"):
            scopes = ["建成区（手册【体检内容】口径）",
                      "城市辖区（手册【测算方法】口径）【待核·两口径冲突不选边】"]
        else:
            scopes = [scope] if scope else ["【待核·未列计算单元】"]
        dens = [den] if den and den != "—" and den != "/" else []

        def add(p: str, o: object) -> None:
            """统一写入口：批注覆盖层优先；值为 None 表示删该属性。"""
            if p in ov:  # ov 已按 seq 取出；不要再加 seq in ov（内层字典无编号键）
                v = ov[p]
                if v is None:
                    return
                for item in (v if isinstance(v, list) else [v]):
                    g.add((ind, UR[p], Literal(item, lang="zh")))
                return
            g.add((ind, UR[p], Literal(o, lang="zh")))

        add("calcForm", form)
        add("calcParadigm", para)
        add("numeratorExpr", num)
        if "denominatorExpr" not in ov:  # 覆盖层自带分母时，不写原分母（防两值并存）
            for d in dens:
                add("denominatorExpr", d)
        else:
            add("denominatorExpr", "")  # 触发覆盖分支
        # 计算式原文取已审资产（YAML），零拼接；手册未列分式/口径冲突留空不臆造
        if seq in NO_FORMULA or seq in FORMULA_CONFLICT:
            add("formulaExpr", "")
        else:
            add("formulaExpr", yform)
        for s in scopes:
            add("calcScope", s)
        add("timeBasis", t_basis or "【待核·源未列时间基准】")
        add("dataSourceNote", src or "【待核·源未列数据来源】")
        add("dimensionUnit", unit or "【待核·未列单位】")
        add("calcStatus", calc_status)
        add("sourceRef", src_ref)
        if basis:
            add("calcBasisText", basis)
        for c in caveat:
            add("caliberCaveat", c)
        if not caveat and "caliberCaveat" in ov:  # 原无 caveat 但批注新增（如 36/44/51）
            add("caliberCaveat", "")
        # 11-27 新增：计算前置判定阈值/表达式（仅覆盖层提供时写，属"怎么算"非评价档位）
        for p in ("judgeThreshold", "judgeExpr"):
            if p in ov:
                add(p, "")  # 触发覆盖分支，值由 ov 提供

        # 共性因子（按源表字段可实证标注，不臆造）
        factors = ["F1统计范围", "F4分子族", "F6计算形态", "F7单位量纲"]
        if dens:
            factors.append("F3分母族")
        if t_basis and "待核" not in t_basis:
            factors.append("F2时间基准")
        if src and "待核" not in src:
            factors.append("F8数据来源")
        if seq in ("19", "22", "27", "38", "48"):
            factors.append("F5空间计算")
        for fac in factors:
            add("commonFactor", fac)
        g.add((ind, UR["requiresGIS"],
               Literal(seq in ("19", "22", "27", "38", "48"), datatype=XSD.boolean)))
        if seq in ("38", "45"):
            add("applicability", "适用性限定，见 caliberCaveat")  # 45 被批注覆盖为 None → 不写

    # ---- 城区 29 项：源文档 §四逐条表 ----
    for seq, name, form, num, den, scope, unit in city_rows:
        f = formula.get(seq, {})
        yi = yidx[seq]
        emit(seq, form, num, den, scope, f.get("time", ""), f.get("source", ""),
             unit, f.get("basis", ""), yi["formula"], CAVEATS.get(seq, []),
             local=False, src_ref="城区指标计算规则与共性因子-v1.md §四；指标公式展开表-v1.md §一",
             calc_status="【手册口径】")

    # ---- 前 26 项：公式展开表 §一（二）+ YAML 公式原文 ----
    for seq in (str(i) for i in range(1, 27)):
        f = formula[seq]
        yi = yidx[seq]
        caveats = []
        if seq == "12":
            caveats.append(LOCAL_12_NOTE)
        emit(seq, LOCAL_FORM_EXCEPTION.get(seq, LOCAL_FORM_DEFAULT),
             f["num"], f["den"], f["scope"], f["time"], f["source"],
             yi["unit"], f["basis"], yi["formula"], caveats,
             local=True, src_ref="指标公式展开表-v1.md §一（二）；55项指标.yaml",
             calc_status="【手册·数据获取方式口径】")

    return g, 55


def verify(g: Graph, n_rules: int) -> bool:
    ok = True

    def chk(cond: bool, msg: str) -> None:
        nonlocal ok
        print(("  [OK] " if cond else "  [FAIL] ") + msg)
        ok = ok and cond

    ns = f"PREFIX ur: <{NS}>\n"
    # 1) 1–55 全覆盖，每条均有大类与细类
    q = ns + "SELECT (COUNT(DISTINCT ?i) AS ?c) WHERE { ?i ur:calcForm ?f ; ur:calcParadigm ?p }"
    n = int(list(g.query(q))[0].c)
    chk(n == 55, f"计算规则数（大类+细类齐全）{n}（应 55）")
    # B 案断言：55 个主体全带 CalculationRule 类型；负向对照——无漏挂、无误挂
    typed = set(g.subjects(RDF.type, UR.CalculationRule))
    chk(len(typed) == 55, f"CalculationRule 类型主体 {len(typed)}（应 55）")
    missing_type = [s for s in g.subjects(UR.calcForm, None) if s not in typed]
    chk(not missing_type, f"负向对照：无主体漏挂 CalculationRule 类型（漏 {len(missing_type)}）")
    stray_type = [s for s in typed if str(s).split("#")[-1] not in {f"Indicator_{i}" for i in range(1, 56)}]
    chk(not stray_type, f"负向对照：无 Indicator_N 之外的主体误挂类型（误 {len(stray_type)}）")
    ids = {int(str(s).split("#")[-1].replace("Indicator_", ""))
           for s in g.subjects(UR.calcForm, None)}
    chk(ids == set(range(1, 56)), f"编号全集 1-55：缺 {sorted(set(range(1,56)) - ids)}，多 {sorted(ids - set(range(1,56)))}")

    # 2) 定案形态归属：19/22→R1、12→R3、其余 23 条→R4；城区 29 条仍 R1–R6
    for seq, want in [("19", "R1"), ("22", "R1"), ("12", "R3"), ("14", "R4"), ("24", "R4")]:
        got = str(g.value(UR[f"Indicator_{seq}"], UR.calcForm))
        chk(got == want, f"指标 {seq} 大类={got}（应 {want}）")
    q = ns + 'SELECT (COUNT(*) AS ?c) WHERE { VALUES ?i { %s } ?i ur:calcForm ?f FILTER(STR(?f)="R4") }' % " ".join(
        f"ur:Indicator_{i}" for i in range(1, 27) if str(i) not in LOCAL_FORM_EXCEPTION)
    n = int(list(g.query(q))[0].c)
    chk(n == 23, f"前26项默认 R4 条数 {n}（应 23）")
    q = ns + "SELECT (COUNT(DISTINCT ?i) AS ?c) WHERE { ?i ur:calcForm ?f FILTER(?i != ur:Indicator_1) }"
    # 城区 37/39 细类已按 11-09 析出纠正
    chk(str(g.value(UR["Indicator_37"], UR.calcParadigm)) == "R6", "城区 37 细类=R6（旧 D 已纠正）")
    chk(str(g.value(UR["Indicator_39"], UR.calcParadigm)) == "R5", "城区 39 细类=R5（旧 D 已纠正）")

    # 3) 11-26 批注落地：17 条裁定编号每条至少有一个批注标记字段
    landed = 0
    for seq, ov in REVIEW_20261126.items():
        s = UR[f"Indicator_{seq}"]
        hit = any(any("11-26批注" in str(o) for o in g.objects(s, UR[p]))
                  for p in ("caliberCaveat", "formulaExpr", "calcScope", "timeBasis"))
        landed += int(hit)
    chk(landed == len(REVIEW_20261126), f"11-26 批注落地编号 {landed}（应 {len(REVIEW_20261126)}）")

    # 3b) 该消项的【待核】已消：批注编号不再有【待核】字样
    stale = []
    for seq in REVIEW_20261126:
        s = UR[f"Indicator_{seq}"]
        for p, o in g.predicate_objects(s):
            if isinstance(o, Literal) and "【待核" in str(o):
                stale.append((seq, str(p).split("#")[-1]))
    chk(not stale, f"批注编号残留【待核】{stale}（应空）")

    # 3c) 不该动的仍在：52 的 YAML 公式内含【待核】说明（大王未批注该条）
    v52 = str(g.value(UR["Indicator_52"], UR.formulaExpr))
    chk("【待核" in v52, "指标 52 原【待核】说明未被误消（负向对照）")

    # 3d) 11-27 大王定稿指标 11 三步口径落地
    i11 = UR["Indicator_11"]
    f11 = str(g.value(i11, UR.formulaExpr))
    chk("三步" in f11 and "25%" in f11 and "小区户数" in f11, "指标11 三步口径已落 formulaExpr")
    chk(str(g.value(i11, UR.judgeThreshold)) == "25%", "指标11 判定阈值=25%")
    chk("缺口比例" in str(g.value(i11, UR.judgeExpr)), "指标11 判定表达式已落")
    chk("统筹周边仍不足" not in f11 and "1车位/户" not in f11,
        "指标11 手册旧口径已整体替代（负向测试）")
    chk(all("11-27" in str(o) for o in g.objects(i11, UR.caliberCaveat)),
        "指标11 11-27 定稿标记齐")
    # 其它编号不得误带 judgeThreshold（负向对照）
    n_th = len(list(g.subjects(UR.judgeThreshold, None)))
    chk(n_th == 1, f"judgeThreshold 仅指标11 一条（实际 {n_th}）")

    # 3e) 12-01 大王定稿（架构纠正）：29 分母只引用概念，不写死数值
    i29 = UR["Indicator_29"]
    dens29 = [str(o) for o in g.objects(i29, UR.denominatorExpr)]
    chk(len(dens29) == 1 and "建成区常住人口" in dens29[0] and "PermanentPopulation" in dens29[0],
        f"指标29 分母=建成区常住人口概念（主TTL PermanentPopulation）（{dens29}）")
    chk(all("640500" not in s for s in dens29),
        "指标29 分母不含硬编码数值 640500（负向：语义层不写值）")
    chk(all("全市常住人口" not in s for s in dens29),
        "指标29 分母不含『全市常住人口』（大王：无此概念）")
    chk(any("12-01" in str(o) and "ABox" in str(o) for o in g.objects(i29, UR.caliberCaveat)),
        "指标29 12-01 架构纠正留痕已落 caliberCaveat（指向 ABox 值）")
    # 负向对照：其他指标分母不得被误改（如 30 建成区面积仍在）
    chk(any("建成区面积" in str(o) for o in g.objects(UR["Indicator_30"], UR.denominatorExpr)),
        "指标30 分母『建成区面积』未被误改（负向对照）")

    # 4) 未列分式/口径冲突者公式字段为空（负向：不臆造）
    blank = NO_FORMULA | FORMULA_CONFLICT
    q = ns + 'SELECT (COUNT(DISTINCT ?i) AS ?c) WHERE { VALUES ?i { %s } ?i ur:formulaExpr ?f FILTER(STR(?f)!="") }' % " ".join(f"ur:Indicator_{s}" for s in blank)
    n = int(list(g.query(q))[0].c)
    chk(n == 0, f"未列分式/口径冲突却被填公式 {n} 条（应 0）")
    # 4a) 批注给出的分式必须落盘（43/44/47 由大王给出，非臆造）
    for seq in ("28", "43", "44", "47", "51"):
        f = str(g.value(UR[f"Indicator_{seq}"], UR.formulaExpr))
        chk(bool(f), f"指标 {seq} 批注公式已落盘（{f[:24]}）")
    chk(not list(g.objects(UR["Indicator_37"], UR.denominatorExpr)),
        "指标 37 取普通平均后无加权分母（负向）")
    chk("纳入监测网络的危大工程数" in str(g.value(UR["Indicator_51"], UR.formulaExpr)),
        "指标 51 公式分子与手册 numeratorExpr 一致")

    # 4b) 12 号 R3 的缺口说明必须落盘（防定案口径丢失）
    note = [str(o) for o in g.objects(UR["Indicator_12"], UR.caliberCaveat)]
    chk(any("供需缺口求和" in s and "非年度差分" in s for s in note), "指标 12 缺口求和说明已落盘")

    # 4c) 负向测试：T 系列剔除——图中无 Indicator_T* 主体、无「T 系列」字样
    txt = g.serialize(format="turtle")
    t_hits = [f"Indicator_T{i}" for i in range(5, 15) if f"Indicator_T{i}" in txt]
    chk(not t_hits, f"T 系列主体残留 {t_hits}（应空）")
    chk("T系列" not in txt and "T 系列" not in txt, "T 系列说明文字未混入 TTL（应无）")

    # 5) 术语隔离：计算规则层不得把四档评级**作为取值**写入；三档判定属计算前置，允许
    #    精确判别：字面量恰好等于评级词才算混入；指标 11 正式名称「统筹周边仍不足」
    #    是自然措辞（与 W-B09 同类陷阱），不做全文包含匹配。
    bad = sorted({str(o) for o in g.objects(None, None)
                  if isinstance(o, Literal) and str(o) in BANNED_TERMS})
    chk(not bad, f"四档评级词作为取值混入计算层 {bad}（应空；自然措辞不受此限）")

    # 6) 不新建类（负向：无 owl:Class 声明）
    chk(len(list(g.subjects(RDF.type, OWL.Class))) == 0, "未新建 owl:Class（主 TBox 不动）")

    # 7) SPARQL 完整读出前 26 与城区各一项（含细类）
    for seq in ("14", "27"):
        q = ns + f"""SELECT ?f ?p ?n ?t ?u WHERE {{
          ur:Indicator_{seq} ur:calcForm ?f ; ur:calcParadigm ?p ; ur:numeratorExpr ?n ;
                            ur:timeBasis ?t ; ur:dimensionUnit ?u .
        }} LIMIT 1"""
        chk(len(list(g.query(q))) >= 1, f"SPARQL 完整读出指标 {seq} 算法（大类/细类/分子/时间/量纲）")

    # 8) 无真名 / 无绝对路径 / CRLF
    chk("中设" not in txt and "E:\\" not in txt and "/Users/" not in txt, "源码级脱敏：无真名/绝对路径")
    chk("\r" not in txt, "CRLF=0")
    return ok


def main() -> int:
    print("== W-B08 生成计算规则 TTL（55 项：前 26 + 城区 29；T5-T14 已剔除）==")
    g, n = build()
    txt = g.serialize(format="turtle")
    n_cr = txt.count("\r")
    print(f"  构建 {n} 条规则 / {len(g)} 三元组")
    print("== 校验（断言前置写盘）==")
    ok = verify(g, n)
    # B 案前置断言：18 个属性必须在主 TBox 有正式定义，且定义域单类 CalculationRule
    onto = Graph().parse(str(PROJ / "03-本体模型/城市体检-更新本体.ttl"), format="turtle")
    undefined = [p for p in PROPS if (UR[p], RDF.type, OWL.DatatypeProperty) not in onto]
    print(f"  [主TBox] 18 属性已定义（缺失 {len(undefined)}）")
    ok &= not undefined
    bad_dom = [p for p in PROPS if list(onto.objects(UR[p], RDFS.domain)) != [UR.CalculationRule]]
    print(f"  [主TBox] 定义域单类 CalculationRule（异常 {len(bad_dom)}）")
    ok &= not bad_dom
    ok &= n_cr == 0
    print(f"  [CRLF] {n_cr} {'OK' if n_cr == 0 else 'FAIL'}")
    if not ok:
        print("== 结论 == 断言失败，不写盘 ❌")
        return 1
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        f.write(txt)
    print(f"  写出 {OUT.name}（{len(OUT.read_bytes())} 字节）")
    print("== 结论 == 全部断言通过 ✅")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
