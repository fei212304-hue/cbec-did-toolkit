# cbec-did-toolkit

跨境电商综试区政策（DID）对上市公司影响的一站式实证分析工具包。

把「政策冲击 → 企业行为」的 DID 研究流程做成**可复用模块**：数据合并 → 政策虚拟变量构建 → 论文格式图表 → 平行趋势检验 → **被解释变量口径诊断** → **异质性检验** → **三线表自动导出**。换数据、换被解释变量只需改一个配置文件，不用动功能源码。同时提供 Python 与 Stata 两套实现。

[![tests](https://github.com/fei212304-hue/cbec-did-toolkit/actions/workflows/test.yml/badge.svg)](https://github.com/fei212304-hue/cbec-did-toolkit/actions/workflows/test.yml)
[![License: CC BY-NC 4.0](https://img.shields.io/badge/License-CC%20BY--NC%204.0-lightgrey.svg)](LICENSE)

[在线展示页（GitHub Pages）](https://fei212304-hue.github.io/cbec-did-toolkit/)

> **v2 更新**：新增功能 5–7（口径诊断、异质性检验、三线表导出），原有功能 1–4 未改动。
> 为什么需要「口径诊断」这个看起来多余的一步？见 [docs/PITFALLS.md](docs/PITFALLS.md) 第 1 条。

---

## 功能一览

| 模块 | 功能 | Python | Stata |
|------|------|--------|-------|
| 1 | 上市公司财务 × 综试区政策数据合并（省份+城市+年份，m:1） | `src/data_merge.py` | `do/01_merge_firm_policy.do` |
| 2 | 由城市获批年份构建 Treat / Post / DID 虚拟变量（含控制组） | `src/policy_did.py` | `do/02_build_policy_did.do` |
| 3 | 描述性统计折线图（论文格式，3 种版式） | `src/trend_plot.py` | — |
| 4 | 事件研究回归 + 平行趋势检验图 + 前定系数联合检验 | `src/event_study.py` | `do/03_event_study_parallel_trend.do` |
| 5 | **被解释变量口径诊断**：7 种口径 × 基准回归的敏感性矩阵 | `src/diagnose.py` | — |
| 6 | **异质性检验**：分组子样本回归 + 交互项 Wald 组间差异检验 | `src/heterogeneity.py` | — |
| 7 | **三线表 docx 导出 + 异质性森林图** | `src/export.py` | — |

所有可变参数集中在 **`src/config.py`**：数据路径、合并键、变量名、被解释变量、控制变量、事件窗口、分组维度、字体、分辨率与检验显著性水平。

---

## 目录结构

```
cbec-did-toolkit/
├── README.md                  本文件
├── LICENSE                    CC BY-NC 4.0 许可（非商业）
├── requirements.txt           Python 依赖
├── run_all.py                 一键跑通七步主流程
├── src/                       Python 功能模块（参数化）
│   ├── config.py              配置中心：改这里换数据/换变量/换分组维度
│   ├── data_merge.py          功能1：数据合并（自动剔水印列）
│   ├── policy_did.py          功能2：DID 变量构建（含控制组）
│   ├── trend_plot.py          功能3：时间趋势折线图
│   ├── event_study.py         功能4：事件研究 + 平行趋势 + 联合检验
│   ├── diagnose.py            功能5：被解释变量口径诊断（v2 新增）
│   ├── heterogeneity.py       功能6：异质性检验 + 组间差异（v2 新增）
│   └── export.py              功能7：三线表 docx + 森林图（v2 新增）
├── do/                        Stata 对应实现（中英文对照文件名）
├── data/
│   ├── raw/                   原始数据
│   │   ├── listed_firm_financial_raw.dta        上市公司财务（剔除金融/ST/PT，已缩尾）
│   │   ├── cbec_city_policy_raw.dta             综试区城市-年份政策面板
│   │   ├── cbec_approved_cities_cleaned.xlsx    整理版八批城市名单（182 城）
│   │   └── cbec_approved_cities_list.docx       综试区名单原文
│   └── processed/             处理后数据
│       ├── firm_financial_merged_policy.dta     财务合并政策
│       ├── policy_did_city_year.dta             城市-年份 DID 面板（含控制组）
│       └── firm_financial_with_did.dta          最终分析数据（含 DID）
├── examples/
│   ├── demo_trend_data.csv    折线图演示数据
│   └── demo_hetero_data.csv   异质性检验演示数据（纯合成，240 企 × 9 年）
├── docs/
│   ├── index.html             GitHub Pages 展示页
│   └── PITFALLS.md            DID 实证的 6 个坑与验证方法（v2 新增）
├── tests/
│   ├── test_toolkit.py        功能 1–4 回归测试
│   └── test_hetero.py         功能 5–7 回归测试（v2 新增）
├── .github/workflows/test.yml GitHub Actions CI
└── output/
    ├── figures/               结果图（PNG 300dpi + PDF 矢量）
    └── tables/                汇总表、系数表与检验报告
```

> 本地原始备份（含数据供应商水印列）放在仓库根目录的 `.backup_original/`，已加入 `.gitignore`，不会上传。

### Stata do 文件中英文对照

| 中文名 | 英文名 | 对应功能 |
|---|---|---|
| `合并上市公司与跨境电商政策.do` | `01_merge_firm_policy.do` | 功能 1 |
| `构建跨境电商政策虚拟变量.do` | `02_build_policy_did.do` | 功能 2 |
| `平行趋势检验_事件研究.do` | `03_event_study_parallel_trend.do` | 功能 4 |

两组文件内容完全相同，英文别名方便非 Windows 系统使用。do 文件内部注释仍是中文。

---

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 一键跑通全流程

```bash
python run_all.py
```

会依次执行七步，结果输出到 `output/`。步骤 5–7 若找不到最终分析数据，会自动退回 `examples/demo_hetero_data.csv`，保证 clone 下来即可跑通。

### 3. 两种导入方式都支持

```python
# 方式 A：标准包导入（推荐）
from src.config import CFG
from src.data_merge import load_and_merge
from src.event_study import run_full
from src.diagnose import run_full as diag_full
from src.heterogeneity import run_full as hetero_full

# 方式 B：扁平导入（把 src 加进 sys.path）
import sys; sys.path.insert(0, "src")
from config import CFG
from data_merge import load_and_merge
```

示例：

```python
import pandas as pd
from src.data_merge import load_and_merge
from src.policy_did import load_list_and_build
from src.event_study import run_full
from src.diagnose import run_full as diag_full, attach_clean_dv
from src.heterogeneity import run_full as hetero_full
from src.export import forest_plot, build_heterogeneity_docx

# 功能1：合并
merged, report = load_and_merge()
print(report)                       # 匹配率 90.54%

# 功能2：DID 面板（默认含控制组）
panel = load_list_and_build()
print("实验组/控制组:", (panel["Treat_CBEC"] == 1).sum(),
                      (panel["Treat_CBEC"] == 0).sum())

df = pd.read_stata("data/processed/firm_financial_with_did.dta",
                   convert_categoricals=False)

# 功能4：事件研究 + 平行趋势联合检验
r = run_full(df, dep_var="AgC1_1")
print(r["pretest"])                 # Wald chi2 联合检验

# 功能5：口径诊断 —— 先看清结论对极端值处理有多敏感
diag = diag_full(df, dep_var="AgC1_1")
print(diag["table"])                # 7 种口径 × 基准回归
print(diag["verdict"])              # 稳健 / 偏弱 / 高度敏感

# 挑一个经济含义最干净的口径（不是挑最显著的！）
df2, ycol = attach_clean_dv(df, "AgC1_1", "drop_then_win")

# 功能6：异质性检验（分组维度在 config.HETERO_DIMS 里配）
het = hetero_full(df2, dep_var=ycol)
print(het["diff"])                  # 组间差异 Wald 检验
print(het["skipped"])               # 被判为不可识别的分组及原因

# 功能7：出三线表与森林图
png, pdf = forest_plot(het["detail"], out_prefix="异质性森林图")
build_heterogeneity_docx(
    {"(1) 治理类": diag["table"].iloc[0]}, het["detail"], het["diff"],
    "output/tables/异质性检验结果.docx")
```

### 4. 换成你自己的数据

只改 `src/config.py`：

- `DEFAULT_DEP_VAR`：被解释变量名
- `DEFAULT_CTRL`：控制变量列表
- `FIN_RAW` / `POLICY_RAW`：原始数据文件名
- `EVENT_MIN` / `EVENT_MAX` / `EVENT_BASE`：事件研究窗口与基准期
- `PRETEST_ALPHA`：前定系数联合检验的显著性水平
- `DV_UPPER_BOUND` / `DV_WINSOR`：口径诊断的异常值阈值与缩尾比例
- `HETERO_DIMS`：异质性分组维度（名称 / 变量 / 高低组标签 / 分组方式）
- `PAGE_WIDTH_CM`：三线表可用版心宽度

分组维度支持三种声明方式：

```python
{"name": "产权性质", "col": "SOE",      "hi": "国有", "lo": "非国有", "type": "binary"},
{"name": "企业规模", "col": "Size",     "hi": "大",   "lo": "小",     "type": "firm_mean_median"},
{"name": "行业属性", "col": "Industry", "hi": "制造", "lo": "非制造", "type": "startswith", "token": "C"},
```

Stata 用户改对应 `do/*.do` 文件开头的 `local dep`、`local data` 等宏即可。功能 5–7 目前只有 Python 实现（Stata 端的 `esttab` 可完成类似的三线表导出）。

### 5. 跑测试

```bash
python -m unittest discover -s tests -v
```

GitHub Actions 在每次 push / PR 时自动跑同一套测试。`tests/test_hetero.py` 覆盖功能 5–7，其中 15 个用例对应 `docs/PITFALLS.md` 里的每一个坑。

---

## 实证设定说明

- **合并键**：财务表无「城市代码」字段，只能按 `省份 + 城市 + 年份` 字符串匹配（m:1，多对一）。实测匹配 53,636 / 59,241 行，匹配率 **90.54%**；未匹配的 5,605 行主要是注册地在县级市或境外的公司，政策表只覆盖 315 个地级市，`_merge_policy==1` 可筛出。
- **DID 变量**：`Treat`=城市在综试区名单；`Post`=年份≥获批年份；`DID`=Treat×Post。名单联网核实为**八批（截至 2025-04，无第九批）**，共 182 城；2025 年撤销的海口、三亚、阿拉山口按首次获批年份保留并已注明。
- **DID 面板的实验组/控制组**：默认 `load_list_and_build()` 从政策原始表构建 315 城 × 26 年 = 8,190 行面板，其中 **182 城 Treat=1（4,732 行）、133 城 Treat=0（3,458 行）**，可直接用于 DID 回归。若只需展示政策城市自身形态，可用 `load_list_and_build(source="list")`，但该模式全部 Treat=1，**不能用于 DID 回归**。
- **事件研究**：`rel = 年份 − 获批年份`，窗口 −8 ~ +5，基准期 −1；双向固定效应（企业 + 年份），标准误聚类到企业层面。默认样本 N=55,430。
- **异质性检验**：分组子样本回归 + 交互项模型 Wald 检验（H₀: 两组系数相等）。分组变量一律时不变（连续变量取企业全期均值），避免分组被政策反噬。回归前自动检查可识别性：组内无从未处理企业**且**处理时点唯一的分组会被跳过（如"直辖市 vs 其他"，京津沪渝全在首批，处理变量被年份固定效应吸收）。
- **口径诊断**：7 种被解释变量处理方式（原始 / 剔除异常 / 1%-99% 缩尾 / 5%-95% 缩尾 / 先剔后缩 / 对数 / 分位秩）各跑一遍基准回归，输出敏感性矩阵。**不是用来挑显著口径的**，而是用来判断结论有多依赖极端值处理。

### 关键发现（默认设定下）

平行趋势结论与效应大小都**强依赖被解释变量的口径**，这件事本身是本工具包最重要的发现：

| 口径 | 政策前联合检验 | 政策当期系数 |
|---|---|---|
| 1%/99% 缩尾 | Wald χ²(7) = 9.11，**p = 0.245** 通过 | +0.057（p = 0.017） |
| 原始值 | Wald χ²(7) = 6.46，**p = 0.487** 通过 | +0.169（p = 0.007） |
| 剔除 >100% / 5%-95% 缩尾 / 先剔后缩 | **p = 0.005~0.012，全部被拒绝** | 0.001~0.006 |

同时，基准 DID 系数随口径从 0.0986 掉到 0.0011，**相差 88 倍**。也就是说：能通过前定检验的口径都保留了右尾观测，而真正清掉右尾的口径前定检验全部不通过。因此本仓库**不宣称**「政策显著降低企业代理成本」，只把它作为工具链的演示数据集。完整矩阵见 `output/tables/口径诊断_敏感性矩阵.csv`，讨论见 `docs/PITFALLS.md` 与[展示页](https://fei212304-hue.github.io/cbec-did-toolkit/)的「这个工具查出了什么」一节。

> 统计量口径说明：linearmodels 的 `wald_test` 返回 χ²(q) 统计量，论文中应写「Wald χ² 检验」，不要误标为 F 值。

**为什么口径一动、结论就翻**：管理费用率均值 0.352、中位数 0.0714，最大值 39.17（营业收入过小导致分母失衡）。效应集中在右尾，缩尾会把右尾压平，于是「显著」变成「不显著」。**这正是功能 5 存在的意义**：先看清自己对口径有多敏感，再决定报什么。细节见 [docs/PITFALLS.md](docs/PITFALLS.md) 第 1 条。

**关于异质性检验（默认设定下）**：用最干净的口径（`drop_then_win`）分组，结果是——

| 维度 | 高组 | 低组 | 组间差异 |
|---|---|---|---|
| 产权性质 | 国有 +0.0062* | 非国有 −0.0025 | F=11.02, **p=0.001 显著** |
| 企业规模 | 大 +0.0014 | 小 +0.0006 | F=2.28, p=0.131 不显著 |
| 行业属性 | 制造 −0.0019 | 非制造 +0.0021 | F=5.87, **p=0.015 显著** |

但要看清前提：**该口径下基准回归 p=0.606 并不显著**。主效应都不成立时，分组显著只能算探索性证据，不能当结论。`run_all.py` 会主动打印这条警告。

这正是本工具包想要传达的态度：

- 企业规模维度两组各自都不显著、组间也不显著 → **不能宣称存在规模异质性**；
- 产权性质、行业属性组间差异显著，但基准不成立 → **只能说"存在结构性差异的迹象"，不能说"政策对国企影响更大"**。

一个能同时输出"显著"和"不显著"、并且会主动警告前置条件不满足的工具，比一个只会报星号的工具更有用。

---

## 数据说明与限制

- 本仓库**包含原始数据与处理后数据**（约 67MB），方便直接复现。
- `examples/demo_hetero_data.csv` 是**纯合成数据**（240 家企业 × 2012–2020，2,160 行），不包含任何真实企业信息，可自由使用。它专门用来演示功能 5–7：内含约 2% 的人为极端值，正好能跑出"缩尾抹掉效应"的现象。
- 财务数据为 A 股上市公司面板，已剔除金融行业、ST/PT 样本并对连续变量缩尾，覆盖 2001—2024 年、5,271 家公司。
- ⚠️ **数据中不含「出口规模」或「高管数字化背景」的真实字段**。参考图示例中的「出口规模」在复现时使用 `AgC1_1`（第一类代理成本-管理费用率）作为形态最接近的代理变量。拿到真实变量后，改 `src/config.py` 的 `DEFAULT_DEP_VAR` 一行即可重出同款图与回归结果。
- 公开版本已**剔除数据供应商水印列**（`知行数据分析`），原始带水印版本仅留本地 `.backup_original/`。所有读入函数也会自动丢弃同名列，防止回灌。
- 出图严格遵循论文格式：中文五号宋体、数字/英文 Times New Roman、300dpi PNG + 矢量 PDF；折线图支持删上/右边框，平行趋势图按参考图保留四边框。

---

## 论文格式说明

`src/trend_plot.py` 的 `style` 参数提供三种版式：

- `split`：上下两个单轴子图，彻底无右边框（最严格合规）
- `merged`：一张双轴图，删右边框线但保留右轴刻度
- `ref`：参考图风格，同图 + 大标记 + 形状区分

图题在图正下方居中、带编号；图题下方可加数据来源行。平行趋势图按参考图使用四边框、实心圆点 + 带帽误差棒、x=0 垂直虚线、y=0 水平实线。

---

## 适用环境

- Python 3.9+（已在 3.13 验证）
- Stata 14+（中文变量名支持）；Stata 端需额外安装 `reghdfe`、`coefplot`（`ssc install reghdfe`、`ssc install coefplot`）

## License

[CC BY-NC 4.0](LICENSE) —— 署名-非商业性使用 4.0 国际许可。允许学习与研究使用、修改与再发布（须署名），**禁止商业用途**。数据来源见各数据表字段说明。
