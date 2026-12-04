# cbec-did-toolkit

跨境电商综试区政策（DID）对上市公司影响的一站式实证分析工具包。

把「政策冲击 → 企业行为」的 DID 研究流程做成**可复用模块**：数据合并 → 政策虚拟变量构建 → 论文格式图表 → 平行趋势检验。换数据、换被解释变量只需改一个配置文件，不用动功能源码。同时提供 Python 与 Stata 两套实现。

[![tests](https://github.com/fei212304-hue/cbec-did-toolkit/actions/workflows/test.yml/badge.svg)](https://github.com/fei212304-hue/cbec-did-toolkit/actions/workflows/test.yml)
[![License: CC BY-NC 4.0](https://img.shields.io/badge/License-CC%20BY--NC%204.0-lightgrey.svg)](LICENSE)

[在线展示页（GitHub Pages）](https://fei212304-hue.github.io/cbec-did-toolkit/)

---

## 功能一览

| 模块 | 功能 | Python | Stata |
|------|------|--------|-------|
| 1 | 上市公司财务 × 综试区政策数据合并（省份+城市+年份，m:1） | `src/data_merge.py` | `do/01_merge_firm_policy.do` |
| 2 | 由城市获批年份构建 Treat / Post / DID 虚拟变量（含控制组） | `src/policy_did.py` | `do/02_build_policy_did.do` |
| 3 | 描述性统计折线图（论文格式，3 种版式） | `src/trend_plot.py` | — |
| 4 | 事件研究回归 + 平行趋势检验图 + 前定系数联合检验 | `src/event_study.py` | `do/03_event_study_parallel_trend.do` |

所有可变参数集中在 **`src/config.py`**：数据路径、合并键、变量名、被解释变量、控制变量、事件窗口、字体、分辨率与检验显著性水平。

---

## 目录结构

```
cbec-did-toolkit/
├── README.md                  本文件
├── LICENSE                    CC BY-NC 4.0 许可（非商业）
├── requirements.txt           Python 依赖
├── run_all.py                 一键跑通四步主流程
├── src/                       Python 功能模块（参数化）
│   ├── config.py              配置中心：改这里换数据/换变量
│   ├── data_merge.py          功能1：数据合并（自动剔水印列）
│   ├── policy_did.py          功能2：DID 变量构建（含控制组）
│   ├── trend_plot.py          功能3：时间趋势折线图
│   └── event_study.py         功能4：事件研究 + 平行趋势 + 联合检验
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
│   └── demo_trend_data.csv    折线图演示数据
├── tests/
│   └── test_toolkit.py        回归测试（unittest，无额外依赖）
├── .github/workflows/test.yml GitHub Actions CI
├── docs/index.html            GitHub Pages 展示页
└── output/
    ├── figures/               结果图（PNG 300dpi + PDF 矢量）
    └── tables/                汇总表、系数表与平行趋势检验报告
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

会依次执行四步，结果输出到 `output/`。

### 3. 两种导入方式都支持

```python
# 方式 A：标准包导入（推荐）
from src.config import CFG
from src.data_merge import load_and_merge
from src.event_study import run_full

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

# 功能1：合并
merged, report = load_and_merge()
print(report)                       # 匹配率 90.54%

# 功能2：DID 面板（默认含控制组）
panel = load_list_and_build()
print("实验组/控制组:", (panel["Treat_CBEC"] == 1).sum(),
                      (panel["Treat_CBEC"] == 0).sum())

# 功能4：事件研究 + 平行趋势联合检验
df = pd.read_stata("data/processed/firm_financial_with_did.dta",
                   convert_categoricals=False)
r = run_full(df, dep_var="AgC1_1")
print(r["points"])                  # 各期系数与 95%CI
print(r["pretest"])                 # Wald chi2 联合检验
```

### 4. 换成你自己的数据

只改 `src/config.py`：

- `DEFAULT_DEP_VAR`：被解释变量名
- `DEFAULT_CTRL`：控制变量列表
- `FIN_RAW` / `POLICY_RAW`：原始数据文件名
- `EVENT_MIN` / `EVENT_MAX` / `EVENT_BASE`：事件研究窗口与基准期
- `PRETEST_ALPHA`：前定系数联合检验的显著性水平

Stata 用户改对应 `do/*.do` 文件开头的 `local dep`、`local data` 等宏即可。

### 5. 跑测试

```bash
python -m unittest discover -s tests -v
```

GitHub Actions 在每次 push / PR 时自动跑同一套测试。

---

## 实证设定说明

- **合并键**：财务表无「城市代码」字段，只能按 `省份 + 城市 + 年份` 字符串匹配（m:1，多对一）。实测匹配 53,636 / 59,241 行，匹配率 **90.54%**；未匹配的 5,605 行主要是注册地在县级市或境外的公司，政策表只覆盖 315 个地级市，`_merge_policy==1` 可筛出。
- **DID 变量**：`Treat`=城市在综试区名单；`Post`=年份≥获批年份；`DID`=Treat×Post。名单联网核实为**八批（截至 2025-04，无第九批）**，共 182 城；2025 年撤销的海口、三亚、阿拉山口按首次获批年份保留并已注明。
- **DID 面板的实验组/控制组**：默认 `load_list_and_build()` 从政策原始表构建 315 城 × 26 年 = 8,190 行面板，其中 **182 城 Treat=1（4,732 行）、133 城 Treat=0（3,458 行）**，可直接用于 DID 回归。若只需展示政策城市自身形态，可用 `load_list_and_build(source="list")`，但该模式全部 Treat=1，**不能用于 DID 回归**。
- **事件研究**：`rel = 年份 − 获批年份`，窗口 −8 ~ +5，基准期 −1；双向固定效应（企业 + 年份），标准误聚类到企业层面。默认样本 N=55,430。

### 关键发现（默认设定下）

政策前各期系数置信区间均跨过零线；更严格的**政策前系数联合检验**（Wald χ²(7) = 6.46，p = 0.487 ≥ 0.05）**不能拒绝「政策前系数联合为 0」的原假设**，因此可以说平行趋势假设未被否定（注意：是"未被否定"，不是"已被证明成立"）。政策当期系数 +0.169、第 2 期 +0.145 显著为正，表明政策实施后指标明显提升。检验细节见 `output/tables/*_平行趋势检验.txt`。

> 统计量口径说明：linearmodels 的 `wald_test` 返回 χ²(q) 统计量，论文中应写「Wald χ² 检验」，不要误标为 F 值。

---

## 数据说明与限制

- 本仓库**包含原始数据与处理后数据**（约 67MB），方便直接复现。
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
